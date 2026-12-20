import io
import re
import json
from datetime import date
from PIL import Image, ImageOps
from captcha.fields import CaptchaField
from captcha.models import CaptchaStore
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.utils.timezone import now
from django.http import JsonResponse, HttpResponse
from django.utils.timezone import localdate
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .models import Recipe, Ingredient, Rating, Package, Menu, Review
from .labels import explicit_no_traces
from .planner import dishes, PROFILES, propose


def error(message, status=400):
    return JsonResponse({"error":message}, status=status)


def csrf_failure(request, reason=""):
    return error("Обновите страницу для подтверждения сеанса.", 403)


def limited(request, event, limit):
    address = request.META.get("HTTP_X_REAL_IP" if settings.PRODUCTION else "REMOTE_ADDR", "-")
    key = f"food.{event}.{address}"
    cache.add(key, 0, 300)
    return cache.incr(key) > limit


def payload(request):
    try:
        data = json.loads(request.body)
        if isinstance(data, dict):
            return data
    except (ValueError, UnicodeError):
        pass
    return {}


@never_cache
@ensure_csrf_cookie
@require_GET
def catalog(request):
    user = request.user
    meals, proof = dishes(user)
    profiles = [dict(name=name, low=low, high=high) for name, low, high in PROFILES]
    result = dict(recipes=list(meals.values()), products=list(Ingredient.objects.order_by("name").values()),
                  user=None, favorites=[], pantry=[], ratings={}, labels=proof, profiles=profiles, plans={},
                  moderator=user.has_perm("menu.moderate_review"), pendingReviews=0)
    if result["moderator"]:
        result["pendingReviews"] = Review.objects.filter(state=Review.State.PENDING).count()
    for item in result["products"]:
        personal = proof.get(item["id"], {}).get("nutrition")
        if personal:
            item["values"] = personal
    if user.is_authenticated:
        result.update(user=user.username, favorites=list(user.dishes.values_list("id", flat=True)),
                      pantry=list(user.foods.values_list("id", flat=True)),
                      ratings=dict(user.rating_set.values_list("recipe_id", "stars")))
        for m in user.menu_set.all():
            profiles[m.profile].update(low=m.low, high=m.high)
            # New package nutrition can change portion sizes. Never restore invalid plans.
            try:
                result["plans"][m.profile] = propose(
                    meals, m.profile, m.low, m.high, m.choices["salad"], m.choices["quick"],
                    fixed=[p["id"] for p in m.choices["items"]])
            except ValueError:
                continue
    return JsonResponse(result)


@never_cache
@require_GET
def challenge(request):
    if limited(request, "challenge", 40):
        return error("Слишком много запросов. Повторите через пять минут.", 429)
    CaptchaStore.remove_expired()
    key = CaptchaStore.generate_key()
    request.session["challenge"] = key
    return JsonResponse({"key":key})


@require_POST
def action(request):
    d = payload(request)
    cmd = d.get("type")
    if cmd in ("login", "register"):
        if limited(request, cmd, 15):
            return error("Повторите через пять минут.", 429)
        name = str(d.get("name", "")).strip().lower()
        password = str(d.get("password", ""))
        if not 3 <= len(name) <= 48 or not 1 <= len(password) <= 128:
            return error("Логин должен содержать от 3 до 48 знаков. Укажите пароль.")
        if cmd == "register":
            key = request.session.pop("challenge", None)
            if not key or key != d.get("key"):
                return error("Обновите проверочный код.")
            try:
                with transaction.atomic():
                    CaptchaField().clean([key, str(d.get("answer",""))])
            except ValidationError:
                CaptchaStore.objects.filter(hashkey=key).delete()
                return error("Код не совпадает. Введите новый код.")
            form = UserCreationForm(dict(username=name, password1=password, password2=password))
            if not form.is_valid():
                return error(next(iter(form.errors.values()))[0])
            try:
                user = form.save()
            except IntegrityError:
                return error("Этот логин уже занят.")
        else:
            user = authenticate(request, username=name, password=password)
            if user is None:
                return error("Неверный логин или пароль.", 401)
        login(request, user)
        return JsonResponse({"user":user.username})
    if not request.user.is_authenticated:
        return error("Сначала войдите.", 401)
    if cmd == "logout":
        logout(request)
        return JsonResponse({})
    if cmd == "pantry":
        obj = Ingredient.objects.filter(pk=str(d.get("id"))).first()
    elif type(d.get("id")) is int and 0 < d["id"] < 1000000:
        obj = Recipe.objects.filter(pk=d["id"]).first()
    else:
        obj = None
    if not obj:
        return error("Нет такой записи.", 404)
    if cmd in ("favorite", "pantry"):
        if d.get("save") is True:
            obj.fans.add(request.user)
        else:
            obj.fans.remove(request.user)
        return JsonResponse({})
    if cmd == "rate" and type(d.get("stars")) is int and d["stars"] in range(1,6):
        Rating.objects.update_or_create(user=request.user, recipe=obj, defaults={"stars": d["stars"]})
        return JsonResponse(obj.rating_set.aggregate(rating=Avg("stars"),votes=Count("id")))
    return error("Проверьте действие и оценку.")


@never_cache
@require_http_methods(["GET","POST","DELETE"])
def package(request, code):
    if not request.user.is_authenticated:
        return error("Сначала войдите.", 401)
    food = Ingredient.objects.filter(pk=code, packaged=True).first()
    if not food:
        return error("Продукт не найден.", 404)
    records = Package.objects.filter(user=request.user, ingredient=food)
    if request.method == "GET":
        obj = records.first()
        if not obj:
            return error("Упаковка не найдена.", 404)
        return HttpResponse(bytes(obj.photo), content_type="image/jpeg")
    if request.method == "DELETE":
        records.delete()
        return JsonResponse({})
    if limited(request,"photos",30):
        return error("Слишком много загрузок. Повторите через пять минут.", 429)
    x = request.POST
    fields = {k:x.get(k,"").strip() for k in ("maker","product","lot","quote","mark")}
    if not all(0 < len(v) <= limit for v,limit in zip(fields.values(),(120,150,80,900,40))):
        return error("Заполните все поля этикетки.")
    if not all(x.get(k) == "yes" for k in ("egg","gluten","ingredients")):
        return error("Нужны все три подтверждения по этой упаковке.")
    if code == "crumb":
        name = re.sub(r"[\s.\-]+", "", fields["product"].casefold().replace("ö", "o"))
        if "drkorner" not in name or "молочн" not in name or "шоколад" not in name:
            return error("Исключение касается только Dr.Korner с молочным шоколадом. Впишите марку и вкус.")
    if not explicit_no_traces(fields["quote"]):
        return error("Нужна прямая надпись об отсутствии следов и яиц, и глютена. Предупреждения и пороговые значения не подходят.")
    fields["mark"] = fields["mark"].upper()
    if fields["mark"].endswith("-000") or not re.fullmatch(r"(?:OATS-)?(?:[A-Z]{2}|РФ)-\d{2,4}-\d{2,5}", fields["mark"]):
        return error("Перенесите код с лицензированного знака, например RU-001-001.")
    try:
        expires = date.fromisoformat(x["expires"])
        if expires < localdate():
            raise ValueError
    except (ValueError, KeyError):
        return error("Укажите действующий срок годности.")
    nutrition = [x.get(k) for k in ("cal","protein","fat","carb")]
    fields["nutrition"] = None
    if any(nutrition) or code == "crumb":
        try:
            values = [float(v.replace(",", ".")) for v in nutrition]
            if not (0 < values[0] <= 900 and all(0 <= n <= 100 for n in values[1:])
                    and sum(values[1:]) <= 102):
                raise ValueError
            fields["nutrition"] = values
        except (ValueError, TypeError, AttributeError):
            return error("Укажите с этикетки ккал и все три показателя БЖУ на 100 г.")
    upload = request.FILES.get("photo")
    if not upload or upload.size > 6*1024**2:
        return error("Нужно фото этикетки в JPEG, PNG или WebP до 6 МБ.")
    try:
        with Image.open(upload, formats=["JPEG","PNG","WEBP"]) as im:
            if im.width * im.height > 26000000 or min(im.size)<250:
                raise ValueError
            im.thumbnail((2000,2000))
            buf = io.BytesIO()
            ImageOps.exif_transpose(im).convert("RGB").save(buf, format="JPEG", quality=90)
    except (OSError, ValueError, Image.DecompressionBombError):
        return error("Фото не читается. Загрузите чёткое изображение этикетки.")
    Package.objects.update_or_create(user=request.user, ingredient=food,
        defaults=dict(**fields, expires=expires, photo=buf.getvalue()))
    return JsonResponse({})


@require_POST
def plan(request):
    d = payload(request)
    if limited(request,"menu",160):
        return error("Слишком много запросов. Повторите позже.",429)
    meals, _ = dishes(request.user)
    try:
        result = propose(meals, d.get("profile"), d.get("low"), d.get("high"),
                         d.get("salad") is True, d.get("quick") is True, d.get("fixed"))
    except ValueError as exc:
        return error(str(exc))
    if d.get("save") is True:
        if not request.user.is_authenticated:
            return error("Войдите, чтобы сохранить меню.",401)
        Menu.objects.update_or_create(user=request.user, profile=result["profile"],
            defaults=dict(low=result["low"],high=result["high"],choices=result))
    return JsonResponse(result)


@never_cache
@require_http_methods(["GET", "POST"])
def reviews(request, recipe_id=None):
    user = request.user
    moderator = user.has_perm("menu.moderate_review")
    queue = recipe_id is None
    if queue and not moderator:
        return error("Доступ только для модератора.", 403)
    if not queue and (recipe_id > 1000000 or not Recipe.objects.filter(pk=recipe_id).exists()):
        return error("Рецепт не найден.", 404)
    states = Review.State
    rows = Review.objects.all()
    if request.method == "GET":
        if queue:
            rows = rows.filter(state=states.PENDING)
        else:
            visible = Q(state=states.APPROVED)
            if user.is_authenticated:
                visible |= Q(user=user)
            rows = rows.filter(visible, recipe_id=recipe_id)
        try:
            before = int(request.GET.get("before", "0"))
            if not 0 <= before < 2**63:
                raise ValueError
        except ValueError:
            return error("Некорректная страница.")
        if before:
            rows = rows.filter(pk__lt=before)
        batch = list(rows.select_related("user")[:21])
        return JsonResponse(dict(more=len(batch)>20, items=[
            dict(id=r.pk, recipe=r.recipe_id, author=r.user.username, created=r.created,
                 body=r.body, state=r.state, mine=r.user_id == user.pk)
            for r in batch[:20]]))
    if not user.is_authenticated:
        return error("Войдите, чтобы написать отзыв.", 401)
    d = payload(request)
    if queue:
        choice = d.get("state")
        idx = d.get("id")
        if type(idx) is not int or not 0 < idx < 2**63 or choice not in (states.APPROVED, states.REJECTED):
            return error("Проверьте решение.")
        source = [states.PENDING] if choice == states.APPROVED else [states.PENDING, states.APPROVED]
        if not rows.filter(pk=idx, state__in=source).update(
                state=choice, moderator=user, moderated_at=now()):
            return error("Отзыв уже обработан. Обновите список.", 409)
        return JsonResponse({})
    body = d.get("body")
    if not isinstance(body, str) or not 1 <= len(body.strip()) <= 1800 or "\x00" in body:
        return error("Введите отзыв длиной до 1800 знаков.")
    if limited(request, "reviews", 15):
        return error("Слишком много отзывов. Попробуйте через пять минут.", 429)
    try:
        with transaction.atomic():
            Review.objects.create(recipe_id=recipe_id, user=user, body=body.strip())
    except IntegrityError:
        return error("Ваш отзыв об этом блюде уже на проверке.", 409)
    return JsonResponse({"state":states.PENDING}, status=201)
