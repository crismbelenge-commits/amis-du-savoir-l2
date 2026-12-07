from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
from cloudinary_storage.storage import MediaCloudinaryStorage, RawMediaCloudinaryStorage

class MemberProfile(models.Model):
    ROLE_STUDENT = "STUDENT"
    ROLE_TREASURER = "TREASURER"
    ROLE_ADMIN = "ADMIN"
    ROLE_CHOICES = [
        (ROLE_STUDENT, "Étudiant"),
        (ROLE_TREASURER, "Trésorier"),
        (ROLE_ADMIN, "Administrateur"),
    ]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member_profile")
    matricule = models.CharField(max_length=40, blank=True, unique=True, null=True)
    phone = models.CharField(max_length=30, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_STUDENT)
    avatar = models.ImageField(storage=MediaCloudinaryStorage(), upload_to="profiles/", blank=True, null=True)
    bio = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

class Subject(models.Model):
    name = models.CharField(max_length=140)
    code = models.CharField(max_length=30, unique=True)
    teacher = models.CharField(max_length=140, blank=True)
    description = models.TextField(blank=True)
    class Meta:
        ordering = ["name"]
    def __str__(self):
        return self.name

class Course(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="courses")
    title = models.CharField(max_length=180)
    summary = models.TextField(blank=True)
    content = models.TextField(blank=True)
    document = models.FileField(storage=RawMediaCloudinaryStorage(), upload_to="courses/", blank=True, null=True)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
    def __str__(self):
        return self.title

class Exercise(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="exercises")
    title = models.CharField(max_length=180)
    statement = models.TextField()
    solution = models.TextField(blank=True)
    attachment = models.FileField(storage=RawMediaCloudinaryStorage(), upload_to="exercises/", blank=True, null=True)
    due_date = models.DateField(blank=True, null=True)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.title

class PracticalWork(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="practicals")
    title = models.CharField(max_length=180)
    instructions = models.TextField()
    attachment = models.FileField(storage=RawMediaCloudinaryStorage(), upload_to="practicals/", blank=True, null=True)
    due_date = models.DateField(blank=True, null=True)
    published = models.BooleanField(default=True)
    def __str__(self):
        return self.title

class Announcement(models.Model):
    title = models.CharField(max_length=180)
    body = models.TextField()
    important = models.BooleanField(default=False)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.title

class ScheduleEvent(models.Model):
    title = models.CharField(max_length=180)
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, blank=True, null=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(blank=True, null=True)
    room = models.CharField(max_length=100, blank=True)
    details = models.TextField(blank=True)
    class Meta:
        ordering = ["starts_at"]
    def __str__(self):
        return self.title

class DiscussionTopic(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, blank=True, null=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=180)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-updated_at"]
    def __str__(self):
        return self.title

class DiscussionReply(models.Model):
    topic = models.ForeignKey(DiscussionTopic, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["created_at"]

class DirectMessage(models.Model):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="received_messages")
    body = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(blank=True, null=True)
    class Meta:
        ordering = ["sent_at"]
    def __str__(self):
        return f"{self.sender} → {self.recipient}"

class WeeklyFee(models.Model):
    WEEK_CHOICES = [
        (1, "Semaine 1"),
        (2, "Semaine 2"),
        (3, "Semaine 3"),
        (4, "Semaine 4"),
    ]

    month = models.DateField(
        help_text="Premier jour du mois concerné"
    )

    week_number = models.PositiveSmallIntegerField(
        choices=WEEK_CHOICES
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    set_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="weekly_fees_created"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["month", "week_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["month", "week_number"],
                name="unique_weekly_fee_per_month"
            )
        ]

    def __str__(self):
        return f"{self.month:%m/%Y} - Semaine {self.week_number} - {self.amount} FC"

class Contribution(models.Model):
    WEEKLY = "WEEKLY"
    BIRTHDAY = "BIRTHDAY"
    SUPPORT = "SUPPORT"
    PRACTICE = "PRACTICE"
    OTHER = "OTHER"

    MOTIVES = [
        (WEEKLY, "Caisse hebdomadaire"),
        (BIRTHDAY, "Anniversaire"),
        (SUPPORT, "Achat support"),
        (PRACTICE, "Pratique"),
        (OTHER, "Autre"),
    ]
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="contributions")

    weekly_fee = models.ForeignKey(
        WeeklyFee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments"
    )

    motive = models.CharField(max_length=20, choices=MOTIVES)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    paid_on = models.DateField(default=timezone.localdate)
    period = models.CharField(max_length=80, blank=True)
    receipt_number = models.CharField(max_length=50, unique=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_contributions")
    note = models.CharField(max_length=250, blank=True)
    def __str__(self):
        return f"{self.receipt_number} - {self.amount} FC"

class Expense(models.Model):
    motive = models.CharField(max_length=80)
    description = models.TextField()
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    spent_on = models.DateField(default=timezone.localdate)
    receipt_file = models.FileField(storage=RawMediaCloudinaryStorage(), upload_to="expenses/", blank=True, null=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    def __str__(self):
        return f"{self.description} - {self.amount} FC"

class GalleryImage(models.Model):
    title = models.CharField(max_length=150)
    image = models.ImageField(storage=MediaCloudinaryStorage(), upload_to="gallery/")
    caption = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.title

class Publication(models.Model):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publications"
    )
    content = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Publication de {self.author.username}"


class PublicationImage(models.Model):
    publication = models.ForeignKey(
        Publication,
        on_delete=models.CASCADE,
        related_name="images"
    )
    image = models.ImageField(storage=MediaCloudinaryStorage(), upload_to="publications/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Photo de {self.publication.author.username}"


class PublicationComment(models.Model):
    publication = models.ForeignKey(
        Publication,
        on_delete=models.CASCADE,
        related_name="comments"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publication_comments"
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Commentaire de {self.author.username}"


class PublicationLike(models.Model):
    publication = models.ForeignKey(
        Publication,
        on_delete=models.CASCADE,
        related_name="likes"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publication_likes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["publication", "user"],
                name="unique_publication_like"
            )
        ]

    def __str__(self):
        return f"{self.user.username} aime une publication"

# ============================================================
# MODULE QUIZ - AMIS DU SAVOIR L2
# ============================================================

class Quiz(models.Model):
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="quizzes"
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)

    duration_minutes = models.PositiveSmallIntegerField(
        default=30,
        validators=[MinValueValidator(1)]
    )

    # NULL = tentatives illimitées
    attempts_limit = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        validators=[MinValueValidator(1)]
    )

    published = models.BooleanField(default=False)
    available_from = models.DateTimeField(blank=True, null=True)
    available_until = models.DateTimeField(blank=True, null=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_quizzes"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Question(models.Model):
    TYPE_MCQ = "MCQ"
    TYPE_TRUE_FALSE = "TRUE_FALSE"
    TYPE_WRITTEN = "WRITTEN"

    TYPE_CHOICES = [
        (TYPE_MCQ, "QCM"),
        (TYPE_TRUE_FALSE, "Vrai ou faux"),
        (TYPE_WRITTEN, "Réponse écrite"),
    ]

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="questions"
    )

    text = models.TextField()

    question_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES
    )

    points = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    order = models.PositiveIntegerField(default=0)

    # Utilisé uniquement pour les questions vrai/faux
    correct_boolean = models.BooleanField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.quiz.title} - Question {self.order}"


class Choice(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="choices"
    )

    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


class QuizAttempt(models.Model):
    STATUS_IN_PROGRESS = "IN_PROGRESS"
    STATUS_PENDING = "PENDING_REVIEW"
    STATUS_GRADED = "GRADED"

    STATUS_CHOICES = [
        (STATUS_IN_PROGRESS, "En cours"),
        (STATUS_PENDING, "En attente de correction"),
        (STATUS_GRADED, "Corrigé"),
    ]

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.PROTECT,
        related_name="attempts"
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_attempts"
    )

    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(blank=True, null=True)
    graded_at = models.DateTimeField(blank=True, null=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_IN_PROGRESS
    )

    score = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00")
    )

    max_score = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00")
    )

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["quiz", "student"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.student.username} - {self.quiz.title}"


class QuizAnswer(models.Model):
    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers"
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.PROTECT,
        related_name="student_answers"
    )

    selected_choice = models.ForeignKey(
        Choice,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="selected_answers"
    )

    boolean_answer = models.BooleanField(
        blank=True,
        null=True
    )

    written_answer = models.TextField(blank=True)

    awarded_points = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        blank=True,
        null=True
    )

    feedback = models.TextField(blank=True)

    corrected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="corrected_quiz_answers"
    )

    corrected_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_quiz_answer_per_question"
            )
        ]

    def __str__(self):
        return f"Réponse de {self.attempt.student.username}"



class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
    )
    message = models.CharField(max_length=255)
    target_url = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.message
