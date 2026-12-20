from django.db import models
from django.contrib.auth.models import User


class Ingredient(models.Model):
    id = models.SlugField(primary_key=True)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=60)
    row = models.PositiveIntegerField()
    fdc = models.PositiveIntegerField()
    values = models.JSONField()  # kcal, protein, fat, carbohydrates per 100 g
    packaged = models.BooleanField(default=True)
    fans = models.ManyToManyField(User, related_name="foods")


class Recipe(models.Model):
    name = models.CharField(max_length=160, unique=True)
    category = models.CharField(max_length=60)
    kind = models.CharField(max_length=60, default="", blank=True)
    pieces = models.PositiveSmallIntegerField(default=0)
    minutes = models.PositiveIntegerField()
    active = models.PositiveIntegerField()
    steps = models.JSONField()
    ingredients = models.ManyToManyField(Ingredient, through="Portion")
    fans = models.ManyToManyField(User, related_name="dishes")


class Portion(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE)
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT)
    grams = models.PositiveIntegerField()

    class Meta:
        unique_together = ("recipe", "ingredient")
        ordering = ["id"]


class Rating(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    stars = models.PositiveSmallIntegerField()

    class Meta:
        unique_together = ("recipe", "user")
        constraints = [models.CheckConstraint(condition=models.Q(stars__range=(1, 5)), name="rating_range")]


class Package(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT)
    product = models.CharField(max_length=150)
    maker = models.CharField(max_length=120)
    lot = models.CharField(max_length=80)
    mark = models.CharField(max_length=40)
    quote = models.TextField()
    expires = models.DateField()
    checked = models.DateField(auto_now=True)
    photo = models.BinaryField()
    nutrition = models.JSONField(null=True)

    class Meta:
        unique_together = ("user", "ingredient")


class Menu(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    profile = models.PositiveSmallIntegerField()
    low = models.PositiveIntegerField()
    high = models.PositiveIntegerField()
    choices = models.JSONField()

    class Meta:
        unique_together = ("user", "profile")


class Review(models.Model):
    class State(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE)
    body = models.CharField(max_length=1800)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    created = models.DateTimeField(auto_now_add=True)
    moderated_at = models.DateTimeField(null=True)
    moderator = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="decisions")

    class Meta:
        ordering = ["-id"]
        permissions = [("moderate_review", "Модерация отзывов о блюдах")]
        indexes = [models.Index(fields=["state", "recipe", "-id"])]
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], condition=models.Q(state="pending"),
                                    name="one_pending_review_per_author_recipe"),
        ]
