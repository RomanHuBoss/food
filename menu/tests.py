import re
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from PIL import Image
from captcha.models import CaptchaStore
from django.conf import settings
from django.contrib.auth.models import AnonymousUser, User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, Client
from django.utils.timezone import localdate
from .labels import explicit_no_traces
from .models import Ingredient, Recipe, Package, Rating
from .planner import PROFILES, dishes, propose


class CookbookTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", stdout=StringIO())
        cls.a = User.objects.create_user(username="tester-one")
        cls.b = User.objects.create_user(username="tester-two")

    def setUp(self):
        cache.clear()

    def post(self, url="action", **data):
        return self.client.post("/api/"+url, data, content_type="application/json")

    def test_seed_calories_images(self):
        call_command("seed", stdout=StringIO())
        meals, _ = dishes(AnonymousUser())
        self.assertEqual(len(meals), 185)
        self.assertEqual(sum(not m["missing"] for m in meals.values()), 148)
        self.assertEqual(len({m["name"] for m in meals.values()}), len(meals))
        foods = {p.id:p for p in Ingredient.objects.all()}
        for entry in meals.values():
            self.assertTrue((Path(settings.BASE_DIR)/"public"/"dishes"/f'{entry["id"]}.webp').is_file())
            self.assertGreaterEqual(len(entry["steps"]),3)
            self.assertLessEqual(entry["active"], 20)
            calories = sum(foods[k].values[0]*g/100 for k,g in entry["ingredients"].items())
            self.assertAlmostEqual(entry["values"][0],calories,places=2)
            self.assertGreater(calories, 0)
        self.assertAlmostEqual(meals[6]["values"][0], 850*.26+360*.86+100*.61+12*.23)
        self.assertEqual(meals[109]["missing"],["rice"])
        # 14.344 + 21.255 + 1.056 g from oats, milk and blueberries. Round once per batch.
        self.assertEqual(meals[112]["values"][2],36.66)

    def test_registration_login_challenge(self):
        data = dict(type="register", name="MyTestUser", password="safe-random-plants-8545")
        self.assertEqual(self.post(**data).status_code,400)
        key = self.client.get("/api/challenge").json()["key"]
        self.assertEqual(self.client.get("/api/image/"+key+"/").status_code,200)
        self.assertEqual(self.post(**data,key=key,answer="wrong").status_code,400)
        self.assertFalse(CaptchaStore.objects.filter(hashkey=key).exists())
        key = self.client.get("/api/challenge").json()["key"]
        answer = CaptchaStore.objects.get(hashkey=key).response
        self.assertEqual(self.post(**data,key=key,answer=answer).status_code, 200)
        self.assertEqual(self.client.get("/api/catalog").json()["user"],"mytestuser")
        self.assertEqual(self.post(type="logout").status_code,200)
        self.assertEqual(self.post(**data,key=key,answer=answer).status_code,400)
        data["type"]="login"
        self.assertEqual(self.post(**data).status_code,200)
        self.assertEqual(self.post(type="login",name=data["name"],password="wrong").status_code,401)

    def test_no_anonymous_writes(self):
        for command in ["favorite","pantry","rate"]:
            self.assertEqual(self.post(type=command,id=1,stars=3,save=True).status_code,401)
        self.assertEqual(self.post("menu",profile=0,low=1400,high=1500,save=True).status_code,401)
        self.assertEqual(self.client.get("/api/package/milk").status_code,401)

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        self.assertEqual(client.post("/api/action", dict(type="favorite",id=3),content_type="application/json").status_code,403)
        client.get("/api/catalog")
        self.assertEqual(client.post("/api/action",dict(type="favorite",id=3,save=True),
                                    content_type="application/json",HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value).status_code,200)

    def test_privacy_and_single_vote(self):
        self.client.force_login(self.a)
        self.post(type="favorite",id=1,save=True)
        self.post(type="pantry",id="tu",save=True)
        self.post(type="rate",id=1,stars=3)
        self.post(type="rate",id=1,stars=5)
        self.assertEqual(self.post(type="rate",id=1,stars=6).status_code,400)
        self.assertEqual(Rating.objects.count(),1)
        self.assertEqual(self.client.get("/api/catalog").json()["favorites"],[1])
        self.client.force_login(self.b)
        self.post(type="rate",id=1,stars=4)
        data=self.client.get("/api/catalog").json()
        self.assertEqual(data["favorites"],[])
        self.assertEqual(data["pantry"],[])
        self.assertEqual(data["ratings"],{"1":4})
        self.assertEqual(dishes(self.b)[0][1]["rating"],4.5)

    def test_screening(self):
        for text in ["Без глютена", "Яиц нет, глютена до 20 ppm", "Может содержать следы яиц и глютена",
                     "Следов глютена нет, содержит яйца", "Следов яиц и глютена нет. Содержит пшеницу",
                     "Не содержит глютен и яйца", "Следов яиц нет", "Глютен не обнаружен"]:
            self.assertFalse(explicit_no_traces(text))
        for text in ["Следов куриных яиц и глютена нет.", "Не содержит следов глютена и яиц",
                     "Следы яиц и глютена отсутствуют.", "Следов яиц нет. Следов глютена нет."]:
            self.assertTrue(explicit_no_traces(text))

    def test_per_package_gates(self):
        self.client.force_login(self.a)
        def upload(key,**overrides):
            out=BytesIO()
            Image.new("RGB",(300,300),"white").save(out,"JPEG")
            data=dict(photo=SimpleUploadedFile("test.jpg",out.getvalue(),"image/jpeg"), product="Тест",
                lot="example",maker="Проверка",quote="Следов яиц и глютена нет.",mark="XX-999-999",
                egg="yes",gluten="yes",ingredients="yes",expires=str(localdate()+timedelta(days=2)))
            data.update(overrides)
            return self.client.post("/api/package/"+key,data).status_code
        self.assertEqual(upload("salt"),404)
        self.assertEqual(upload("crumb"),404)
        for key in ("milk","kefir","sour","cream","curd","tvorog","yeast","jam","bb","bbf","ras","rasf","olive"):
            self.assertEqual(upload(key),404)
        self.assertEqual(upload("moz",cal="249"),400)
        self.assertEqual(upload("moz",cal="249",protein="19",fat="19",carb="0.5"),200)
        own = dishes(self.a)[0][117]
        other = dishes(self.b)[0][117]
        delta = (249 - Ingredient.objects.get(pk="moz").values[0]) * own["ingredients"]["moz"] / 100
        self.assertAlmostEqual(own["values"][0]-other["values"][0],delta)
        self.assertFalse(own["missing"])
        self.assertEqual(other["missing"],["moz"])
        self.assertEqual(upload("rice",egg="no"),400)
        self.assertEqual(upload("rice",quote="Без глютена"),400)
        self.assertEqual(upload("rice",mark="без глютена"),400)
        self.assertEqual(upload("rice",photo="none"),400)
        self.assertEqual(upload("rice",expires=str(localdate()-timedelta(days=1))),400)
        self.assertEqual(upload("rice"),200)
        self.assertEqual(dishes(self.a)[0][109]["missing"],[])
        self.assertEqual(self.client.get("/api/package/rice").status_code,200)
        self.assertEqual(self.post("menu",profile=0,low=1400,high=1500,fixed=[109,6,1,3,4,65],save=True).status_code,200)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get("/api/package/rice").status_code,404)
        self.assertEqual(dishes(self.b)[0][109]["missing"],["rice"])
        self.client.force_login(self.a)
        Package.objects.filter(ingredient_id="rice").update(expires=localdate()-timedelta(days=1))
        self.assertEqual(self.client.get("/api/catalog").json()["plans"],{})
        self.assertEqual(self.client.delete("/api/package/rice").status_code,200)
        self.assertEqual(dishes(self.a)[0][109]["missing"],["rice"])

    def test_planner(self):
        catalog,_=dishes(AnonymousUser())
        for i,(_,lo,hi) in enumerate(PROFILES):
            for quick in [False,True]:
                for salad in [False,True]:
                    for _ in range(10):
                        p=propose(catalog,i,lo,hi,salad,quick)
                        self.assertTrue(lo<=p["total"]<=hi)
                        self.assertEqual(p["total"],sum(v["kcal"] for v in p["items"]))
                        self.assertEqual(len({v["id"] for v in p["items"]}),6+salad)
                        if salad and i<2:
                            self.assertEqual(p["items"][-1]["size"],.25)
                        for v in p["items"]:
                            dish=catalog[v["id"]]
                            self.assertFalse(dish["missing"])
                            if quick:
                                self.assertLessEqual(dish["minutes"],30)
        for fixed in [[109,6,1,3,4,65],[100,6,1,3,1,65],[100,6,1,3,4,109],[]]:
            self.assertEqual(self.post("menu",profile=0,low=1400,high=1500,fixed=fixed).status_code,400)
        self.assertEqual(self.post("menu",profile=0,low=1500,high=1100).status_code,400)
        self.assertEqual(self.post("menu",profile=0,low=9990,high=9999).status_code,400)

    def test_menu_persistence(self):
        self.client.force_login(self.a)
        saved=self.post("menu",profile=3,low=2000,high=2150,save=True).json()
        self.assertEqual(self.client.get("/api/catalog").json()["plans"]["3"],saved)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get("/api/catalog").json()["plans"],{})

    def test_salt_creams_and_baking(self):
        catalog,_=dishes(AnonymousUser())
        self.assertEqual(catalog[21]["ingredients"]["salt"],4)
        self.assertFalse(catalog[21]["missing"])
        self.assertEqual(len([v for v in catalog.values() if v["category"]=="Выпечка"]),40)
        self.assertEqual(len([v for v in catalog.values() if v["kind"]=="Кремы"]),4)
        self.assertFalse(catalog[149]["missing"])
        self.assertEqual(set(catalog[149]["ingredients"]), {"pu","ap","sug","mi","w"})
        for d in catalog.values():
            if d["category"] in ["Горячее","Супы","Закуски","Гарниры","Салаты","Каши"]:
                self.assertIn("salt", d["ingredients"])
                self.assertRegex(" ".join(d["steps"]), r"(?i)сол[иьяею]")
            self.assertFalse(set(d["missing"]) & {"salt","sug","pow"})
            self.assertEqual(d["pieces"] % 4,0)
            if "ap" in d["ingredients"]:
                self.assertRegex(" ".join(d["steps"]), r"(?i)запе|пекит")
        self.assertFalse(Ingredient.objects.filter(id__in=["salt","sug","pow","crumb"],packaged=True).exists())

    def test_dr_korner_family_exception(self):
        catalog,_=dishes(AnonymousUser())
        self.assertEqual(Ingredient.objects.get(pk="crumb").name,
                         "Рисовые хлебцы Dr.Korner с молочным шоколадом")
        self.assertEqual({i:set(r["missing"]) for i,r in catalog.items() if "crumb" in r["ingredients"]},
                         {146:set(), 147:{"coc"}, 148:set(), 172:set(), 176:set()})

    def test_garnec_and_quail(self):
        catalog,_=dishes(AnonymousUser())
        ingredients={p.id:p for p in Ingredient.objects.all()}
        self.assertEqual(ingredients["fl"].row,342)
        self.assertEqual(ingredients["fl"].values,[370,5,1,83])
        self.assertEqual(ingredients["qe"].row,14)
        self.assertEqual(ingredients["qe"].values,[158,13.05,11.09,0.41])
        self.assertFalse(ingredients["fl"].packaged or ingredients["qe"].packaged)
        self.assertFalse(Ingredient.objects.filter(row__in=[9,10,11,12,13,326,339]).exists())
        self.assertEqual([x for x in range(1,153) if "fl" in catalog[x]["ingredients"]],
                         [115,*range(118,145)])
        self.assertEqual(sum("fl" in d["ingredients"] for d in catalog.values()),40)
        self.assertEqual(sum("qe" in d["ingredients"] for d in catalog.values()),42)
        for dish in catalog.values():
            if "fl" in dish["ingredients"]:
                text=" ".join([dish["name"],*dish["steps"]]).lower()
                self.assertIn("garnec",text)
                self.assertNotIn("рисов",text)
                self.assertEqual("крахмал" in text,"st" in dish["ingredients"])
            if "qe" in dish["ingredients"]:
                self.assertEqual(dish["ingredients"]["qe"] % 9,0)
                self.assertIn("перепел"," ".join(dish["steps"]).lower())
            self.assertFalse({"fl","qe"} & set(dish["missing"]))
            for index in range(4):
                expected=sum(ingredients[k].values[index]*g for k,g in dish["ingredients"].items())/100
                self.assertAlmostEqual(dish["values"][index],expected,delta=0.005001)
        self.assertFalse(catalog[153]["missing"])
        self.assertFalse(catalog[162]["missing"])
        self.assertFalse(catalog[157]["missing"])

    def test_dairy_exceptions(self):
        data = self.client.get("/api/catalog").json()
        foods = {p["id"]:p for p in data["products"]}
        dairy = {"milk", "cream", "sour", "kefir", "curd", "tvorog"}
        self.assertEqual({k for k,p in foods.items() if p["exempt"]},
                         dairy | {"olive", "salt", "sug", "pow", "qe", "crumb", "fl", "yeast", "jam", "bb", "bbf", "ras", "rasf"})
        self.assertEqual(foods["kefir"]["values"], [51,3,2.5,4])
        self.assertTrue(all(not foods[k]["packaged"] for k in dairy))
        self.assertTrue(all(foods[k]["packaged"] for k in ("but", "moz", "cheese")))
        dishes_by_id = {r["id"]:r for r in data["recipes"]}
        for key in [116,146,175,176]:
            self.assertEqual(dishes_by_id[key]["missing"],[])
        self.assertFalse(dishes_by_id[131]["missing"])
        self.assertEqual(dishes_by_id[164]["missing"],["but"])
        self.assertEqual(set(dishes_by_id[173]["missing"]),{"cheese","coc"})
        for recipe in data["recipes"]:
            self.assertTrue(dairy.isdisjoint(recipe["missing"]))
            self.assertEqual(set(recipe["missing"]),
                             {k for k in recipe["ingredients"] if foods[k]["packaged"]})

    def test_crepes_and_olive_oil(self):
        catalog,_ = dishes(AnonymousUser())
        oil = Ingredient.objects.get(pk="olive")
        self.assertEqual((oil.row, oil.name, oil.packaged), (32, "Масло оливковое без добавок", False))
        self.assertEqual(oil.values,[884,0,100,0])
        crepes = {i for i,d in catalog.items() if d["kind"] == "Блины" or "блин" in d["name"].lower()}
        self.assertEqual(crepes, {125,133,134,135,166})
        for i in crepes:
            dish = catalog[i]
            self.assertNotIn("but", dish["ingredients"])
            self.assertIn(dish["ingredients"]["olive"], (5,6))
            self.assertNotIn("olive",dish["missing"])
            for steps in (dish["steps"], dish.get("microwave",{}).get("steps",[]),
                          dish.get("berries",{}).get("overrides",{}).values()):
                self.assertNotRegex(" ".join(steps).lower(), r"растоп|сливочн\w* масл")
        blini = catalog[133]
        self.assertFalse(blini["missing"])
        self.assertEqual(blini["pieces"],8)
        self.assertEqual(blini["ingredients"]["cream"]/blini["pieces"],8)
        self.assertEqual(blini["ingredients"]["bb"]/blini["pieces"],30)
        self.assertNotIn("сливк"," ".join(blini["steps"][:3]).lower())
        self.assertEqual(blini["values"][2],46.26)
        self.assertEqual(round(blini["values"][0]/4),294)
        self.assertEqual(catalog[125]["ingredients"]["tvorog"],120)
        self.assertEqual(catalog[182]["ingredients"]["cream"],56)
        self.assertEqual(catalog[182]["ingredients"]["milk"],100)

    def test_revised_baking(self):
        catalog,_ = dishes(AnonymousUser())
        baking = {i for i,d in catalog.items() if i <= 152 and d["category"] == "Выпечка"}
        self.assertEqual(len(baking), 28)
        eggless = {121,123,126,127,129,139,141,145}
        self.assertEqual({i for i in baking if "qe" not in catalog[i]["ingredients"]}, eggless)
        self.assertEqual(catalog[115]["ingredients"]["qe"],54)
        self.assertEqual(catalog[130]["ingredients"]["kefir"],190)
        for i in (115, 133, 148, 170):
            self.assertFalse(catalog[i]["missing"])
        for i in (125,133,134,135):
            self.assertNotIn("st",catalog[i]["ingredients"])
            self.assertEqual(catalog[i]["ingredients"]["qe"],72)
        for i in baking | {115}:
            dish = catalog[i]
            parts = dish["ingredients"]
            overrides = dish.get("berries",{}).get("overrides",{})
            for steps in [dish["steps"], [overrides.get(str(n),s) for n,s in enumerate(dish["steps"],1)]]:
                instructions = " ".join(steps).lower()
                self.assertEqual("qe" in parts, "перепел" in instructions, i)
                self.assertEqual("st" in parts, bool(re.search(r"\bкрахмал(?:а|ом)?\b", instructions)), i)
                self.assertEqual("kefir" in parts, "кефир" in instructions, i)

    def test_parfe_buns_manual_menu(self):
        catalog,_ = dishes(AnonymousUser())
        yeast = Ingredient.objects.get(pk="yeast")
        self.assertEqual((yeast.row, yeast.packaged, yeast.values), (427,False,[400,48,6,38]))
        self.assertIn("Парфэ Декор",yeast.name)
        self.assertFalse(Ingredient.objects.filter(row=426).exists())
        self.assertEqual([i for i,d in catalog.items() if "yeast" in d["ingredients"]],[171])
        bun = catalog[171]
        self.assertEqual((bun["missing"],bun["pieces"],bun["ingredients"]["yeast"]),([],8,3))
        self.assertNotIn("bp",bun["ingredients"])
        self.assertEqual(bun["values"][0],1294.94)
        ids = [115,6,1,171,4,65]
        days = {i:catalog[i] for i in ids}
        # Even when no other afternoon snack is left, automatic plans do not add yeast.
        with self.assertRaises(ValueError):
            propose(days,0,1400,1500)
        fixed = propose(days,0,1400,1500,fixed=ids)
        self.assertEqual(fixed["items"][3]["id"],171)
        self.assertTrue(1400 <= fixed["total"] <= 1500)
        with self.assertRaises(ValueError):
            propose(catalog,0,1400,1500,quick=True,fixed=ids)

    def test_velvet_variants(self):
        catalog,_ = dishes(AnonymousUser())
        self.assertEqual(catalog[172]["missing"],[])
        self.assertIn("crumb",catalog[172]["ingredients"])
        self.assertEqual(set(catalog[173]["missing"]),{"cheese","coc"})
        self.assertEqual(Ingredient.objects.get(pk="cheese").row,302)
        for key in (172,173):
            d = catalog[key]
            self.assertTrue({"be","kefir","fl","qe","cream"} <= d["ingredients"].keys())
            self.assertFalse({"bp","yeast","ras"} & d["ingredients"].keys())
            self.assertRegex(" ".join(d["steps"]), r"сварите|варите")
            self.assertNotIn("уксус"," ".join(d["steps"]))

    def test_apple_methods(self):
        catalog,_ = dishes(AnonymousUser())
        variants = {i:d["microwave"] for i,d in catalog.items() if "microwave" in d}
        self.assertEqual(set(variants),{3,33,92,96,99,102,110,135,148,149,174,175,176,177})
        self.assertEqual({i for i,m in variants.items() if m["whole"]},{3,33,92,102,110,148,174,175,176,177})
        for i,m in variants.items():
            d = catalog[i]
            self.assertIn("ap",d["ingredients"])
            self.assertLess(m["minutes"],d["minutes"])
            self.assertEqual(bool(m.get("frozen")),"bb" in d["ingredients"])
            for overrides in ({},m.get("frozen",{})):
                steps = " ".join(overrides.get(str(n),s) for n,s in enumerate(m["steps"],1))
                self.assertRegex(steps, r"СВЧ|700 Вт")
                self.assertNotRegex(steps.lower(), r"духовк|фольг|190 °|200 °")
        self.assertIn("74 °C"," ".join(variants[33]["steps"]))

    def test_apples_with_tvorog_and_jam(self):
        catalog,_ = dishes(AnonymousUser())
        ingredients = {p["id"]:p for p in self.client.get("/api/catalog").json()["products"]}
        self.assertEqual(ingredients["tvorog"]["row"],284)
        self.assertTrue(ingredients["tvorog"]["exempt"])
        self.assertEqual(ingredients["jam"]["row"],446)
        self.assertTrue(ingredients["jam"]["exempt"])
        self.assertTrue(ingredients["ras"]["exempt"] and ingredients["rasf"]["exempt"])
        self.assertEqual(catalog[175]["values"][0],810)
        self.assertEqual(catalog[175]["berries"]["jam"],40)
        self.assertEqual(catalog[175]["berries"]["raspberry"],20)
        self.assertTrue((Path(settings.BASE_DIR)/"public"/"dishes"/"175-ras.webp").is_file())
        for i in [175,176,177]:
            d=catalog[i]
            self.assertTrue({"ap","sour"} <= d["ingredients"].keys())
            self.assertNotIn("sug",d["ingredients"])
            self.assertEqual(d["missing"],[])
            self.assertEqual(d["pieces"],4)
            self.assertTrue(d["microwave"]["whole"])
            for steps in [d["steps"],d["microwave"]["steps"]]:
                self.assertIn("сметан"," ".join(steps))
                self.assertIn("варень" if i==177 else "творог"," ".join(steps))
        self.assertIn("jam",catalog[177]["ingredients"])

    def test_oven_pots(self):
        catalog,_ = dishes(AnonymousUser())
        pots = [d for d in catalog.values() if d["kind"]=="В горшочках"]
        self.assertEqual({d["id"] for d in pots},set(range(178,186)))
        for d in pots:
            self.assertEqual(d["pieces"],4)
            self.assertFalse(d["missing"])
            self.assertTrue(d["active"] <= 20 and d["minutes"] <= 60)
            steps=" ".join(d["steps"])
            self.assertIn("холодную духовку",steps)
            self.assertIn("горшоч",steps)
            self.assertIn("крыш",steps)
            self.assertNotIn("microwave",d)
            self.assertIn("salt",d["ingredients"])
        self.assertTrue("bf" in catalog[178]["ingredients"] and "bm" in catalog[179]["ingredients"])
        for i in (182,183):
            self.assertIn("63 °C"," ".join(catalog[i]["steps"]))

    def test_berry_options(self):
        for key in ["bb","ras"]:
            self.assertFalse(Ingredient.objects.get(pk=key).packaged)
            self.assertFalse(Ingredient.objects.get(pk=key+"f").packaged)
            self.assertNotEqual(Ingredient.objects.get(pk=key).values, Ingredient.objects.get(pk=key+"f").values)
        catalog,_=dishes(AnonymousUser())
        guided = [d for d in catalog.values() if "berries" in d]
        self.assertEqual(len(guided),33)
        for d in catalog.values():
            self.assertEqual("bb" in d["ingredients"] or d["id"]==175, "berries" in d)
            self.assertFalse({"ras","rasf","bbf"} & d["ingredients"].keys())
        for d in guided:
            self.assertTrue(d["berries"]["finish"])
            self.assertGreater(d["berries"]["raspberry"],0)
            for i,text in d["berries"]["overrides"].items():
                self.assertIn(int(i),range(1,len(d["steps"])+1))
                self.assertNotIn("свежие ягоды",text)

    def test_moderation(self):
        def read_reviews():
            return self.client.get("/api/reviews/1").json()["items"]
        self.assertEqual(self.post("reviews/1",body="Тест").status_code,401)
        self.client.force_login(self.a)
        self.assertEqual(self.post("reviews/1",body=" ").status_code,400)
        self.assertEqual(self.post("reviews/1",body="x"*1801).status_code,400)
        self.assertEqual(self.post("reviews/1",body="Хорошо",state="approved").status_code,201)
        first=read_reviews()[0]
        self.assertEqual(first["state"],"pending")
        self.assertEqual(self.post("reviews/1",body="Повтор").status_code,409)
        self.assertEqual(self.post("moderation",id=first["id"],state="approved").status_code,403)
        self.client.force_login(self.b)
        self.assertEqual(read_reviews(),[])
        self.assertEqual(self.client.get("/api/moderation").status_code,403)
        call_command("set_moderator",self.b.username,stdout=StringIO())
        self.assertTrue(self.client.get("/api/catalog").json()["moderator"])
        self.assertEqual(self.client.get("/api/moderation").json()["items"][0]["body"],"Хорошо")
        self.assertEqual(self.post("moderation",id=first["id"],state="approved").status_code,200)
        self.assertEqual(self.post("moderation",id=first["id"],state="approved").status_code,409)
        self.client.logout()
        self.assertEqual(read_reviews()[0]["body"],"Хорошо")
        self.client.force_login(self.b)
        self.assertEqual(self.post("moderation",id=first["id"],state="rejected").status_code,200)
        self.assertEqual(read_reviews(),[])
        self.client.force_login(self.a)
        self.assertEqual(read_reviews()[0]["state"],"rejected")
        self.assertEqual(self.post("reviews/1",body="Второй").status_code,201)
        self.client.force_login(self.b)
        pending=self.client.get("/api/moderation").json()["items"]
        self.assertEqual(self.post("moderation",id=pending[0]["id"],state="rejected").status_code,200)
        self.client.logout()
        self.assertEqual(read_reviews(),[])
