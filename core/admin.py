
from django.contrib import admin
from django.contrib.auth import get_user_model
from .models import Notification
from .models import (
    MemberProfile, Subject, Course, Exercise, PracticalWork,
    Announcement, ScheduleEvent, DiscussionTopic, DiscussionReply,
    DirectMessage, Contribution, Expense, GalleryImage,
    Quiz, Question, Choice, QuizAttempt, QuizAnswer
)


# ============================================================
# VERIFICATION DES DROITS D'ADMINISTRATION DES QUIZ
# ============================================================

def is_quiz_admin(user):
    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    profile = getattr(user, "member_profile", None)
    return bool(profile and profile.role == "ADMIN")


def notify_students(actor, message, target_url):
    UserModel = get_user_model()
    recipients = UserModel.objects.filter(
        is_active=True,
        member_profile__role="STUDENT",
    ).exclude(pk=actor.pk)

    Notification.objects.bulk_create([
        Notification(
            recipient=user,
            actor=actor,
            message=message,
            target_url=target_url,
        )
        for user in recipients
    ])


class QuizAdminPermissions(admin.ModelAdmin):

    def has_module_permission(self, request):
        return is_quiz_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_quiz_admin(request.user)

    def has_add_permission(self, request):
        return is_quiz_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_quiz_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_quiz_admin(request.user)


# ============================================================
# MEMBRES
# ============================================================

@admin.register(MemberProfile)
class MemberProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "matricule", "role", "phone")
    list_filter = ("role",)
    search_fields = (
        "user__username",
        "user__first_name",
        "user__last_name",
        "matricule",
    )


# ============================================================
# QUIZ
# ============================================================

@admin.register(Quiz)
class QuizAdmin(QuizAdminPermissions):
    list_display = (
        "title",
        "subject",
        "duration_minutes",
        "attempts_limit",
        "published",
        "created_at",
    )
    list_filter = ("published", "subject")
    search_fields = ("title", "description", "subject__name")
    readonly_fields = ("created_at", "updated_at")

    fields = (
        "subject",
        "title",
        "description",
        "duration_minutes",
        "attempts_limit",
        "published",
        "available_from",
        "available_until",
        "created_at",
        "updated_at",
    )

    def save_model(self, request, obj, form, change):
        was_published = (
            Quiz.objects.filter(pk=obj.pk)
            .values_list("published", flat=True)
            .first()
            if change else False
        )

        if not change:
            obj.created_by = request.user

        super().save_model(request, obj, form, change)

        if obj.published and not was_published:
            notify_students(
                request.user,
                f"Un nouveau quiz est disponible : {obj.title}.",
                "/quiz/",
            )


# ============================================================
# QUESTIONS ET CHOIX
# ============================================================

class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2


@admin.register(Question)
class QuestionAdmin(QuizAdminPermissions):
    list_display = (
        "quiz",
        "text",
        "question_type",
        "points",
        "order",
    )
    list_filter = ("question_type", "quiz")
    search_fields = ("text", "quiz__title")
    inlines = [ChoiceInline]


# ============================================================
# TENTATIVES DES ETUDIANTS
# ============================================================

@admin.register(QuizAttempt)
class QuizAttemptAdmin(QuizAdminPermissions):
    list_display = (
        "student",
        "quiz",
        "status",
        "score",
        "max_score",
        "started_at",
        "submitted_at",
    )
    list_filter = ("status", "quiz")
    search_fields = (
        "student__username",
        "student__first_name",
        "student__last_name",
        "quiz__title",
    )
    readonly_fields = (
        "started_at",
        "submitted_at",
        "graded_at",
    )


# ============================================================
# REPONSES ET CORRECTIONS
# ============================================================

@admin.register(QuizAnswer)
class QuizAnswerAdmin(QuizAdminPermissions):
    list_display = (
        "attempt",
        "question",
        "awarded_points",
        "corrected_by",
        "corrected_at",
    )
    list_filter = ("question__question_type",)
    search_fields = (
        "attempt__student__username",
        "question__text",
        "attempt__quiz__title",
    )
    readonly_fields = (
        "corrected_by",
        "corrected_at",
    )


# ============================================================
# AUTRES MODELES EXISTANTS
# ============================================================

admin.site.register(Subject)
admin.site.register(Course)
admin.site.register(Exercise)
admin.site.register(PracticalWork)
@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "important", "published", "created_at")
    list_filter = ("published", "important")
    search_fields = ("title", "body")

    def save_model(self, request, obj, form, change):
        was_published = (
            Announcement.objects.filter(pk=obj.pk)
            .values_list("published", flat=True)
            .first()
            if change else False
        )

        super().save_model(request, obj, form, change)

        if obj.published and not was_published:
            notify_students(
                request.user,
                f"Nouvelle annonce : {obj.title}.",
                "/annonces/",
            )
admin.site.register(ScheduleEvent)
admin.site.register(DiscussionTopic)
admin.site.register(DiscussionReply)
admin.site.register(DirectMessage)
admin.site.register(Contribution)
admin.site.register(Expense)
admin.site.register(GalleryImage)
