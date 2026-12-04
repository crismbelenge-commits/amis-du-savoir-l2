from django.contrib.auth import views as auth_views
from django.urls import path

from . import views


urlpatterns = [
    path("", views.home, name="home"),
    path("inscription/", views.register, name="register"),
    path(
        "connexion/",
        auth_views.LoginView.as_view(template_name="core/login.html"),
        name="login",
    ),
    path(
        "deconnexion/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),
    path("espace/", views.dashboard, name="dashboard"),
    path("profil/", views.profile, name="profile"),
 path("membres/", views.member_list, name="members"),
path(
    "membres/<str:username>/",
    views.member_detail,
    name="member_detail",
),
    path("matieres/", views.subjects, name="subjects"),
    path(
        "matieres/<int:pk>/",
        views.subject_detail,
        name="subject_detail",
    ),
    path("cours/", views.courses, name="courses"),
    path("exercices/", views.exercises, name="exercises"),
    path("tp/", views.practicals, name="practicals"),
    path("emploi-du-temps/", views.schedule, name="schedule"),
    path("annonces/", views.announcements, name="announcements"),
    path("discussions/", views.topics, name="topics"),
    path(
        "discussions/<int:pk>/",
        views.topic_detail,
        name="topic_detail",
    ),
    path("messages/", views.inbox, name="inbox"),
    path(
        "messages/<str:username>/",
        views.conversation,
        name="conversation",
    ),
    path("caisse/", views.finance, name="finance"),
    path(
        "caisse/configurer-semaine/",
        views.configure_weekly_fee,
        name="configure_weekly_fee",
    ),
    path(
        "caisse/cotisation/",
        views.record_contribution,
        name="record_contribution",
    ),
    path(
        "caisse/depense/",
        views.record_expense,
        name="record_expense",
    ),
    path("caisse/cotisation/<int:pk>/modifier/", views.edit_contribution, name="edit_contribution"),
    path("caisse/cotisation/<int:pk>/supprimer/", views.delete_contribution, name="delete_contribution"),
    path("caisse/cotisation/<int:pk>/recu/",views.contribution_receipt_pdf,name="contribution_receipt_pdf",),
path(
    "caisse/rapport-mensuel/",
    views.monthly_finance_pdf,
    name="monthly_finance_pdf",
),
    path("caisse/depense/<int:pk>/modifier/", views.edit_expense, name="edit_expense"),
    path("caisse/depense/<int:pk>/supprimer/", views.delete_expense, name="delete_expense"),
    path("galerie/", views.gallery, name="gallery"),
    path("fil/", views.feed, name="feed"),
    path(
        "fil/commentaire/<int:pk>/",
        views.publication_comment,
        name="publication_comment",
    ),
    path(
        "fil/aimer/<int:pk>/",
        views.publication_like,
        name="publication_like",
    ),
        # =====================================================
    # MODULE QUIZ - ESPACE ETUDIANT
    # =====================================================

    path("quiz/gestion/", views.quiz_manage, name="quiz_manage"),
    path("quiz/gestion/<int:pk>/", views.quiz_detail, name="quiz_detail"),
    path("quiz/gestion/<int:pk>/apercu/", views.quiz_preview, name="quiz_preview"),
    path("quiz/gestion/<int:quiz_pk>/questions/creer/", views.question_create, name="question_create"),
    path("quiz/gestion/<int:quiz_pk>/questions/<int:pk>/modifier/", views.question_edit, name="question_edit"),
    path("quiz/gestion/<int:quiz_pk>/questions/<int:pk>/supprimer/", views.question_delete, name="question_delete"),
    path("quiz/gestion/<int:quiz_pk>/questions/<int:question_pk>/choix/creer/", views.choice_create, name="choice_create"),
    path("quiz/gestion/<int:quiz_pk>/questions/<int:question_pk>/choix/<int:pk>/modifier/", views.choice_edit, name="choice_edit"),
    path("quiz/gestion/<int:quiz_pk>/questions/<int:question_pk>/choix/<int:pk>/supprimer/", views.choice_delete, name="choice_delete"),

    path("quiz/gestion/creer/", views.quiz_create, name="quiz_create"),
    path("quiz/gestion/<int:pk>/modifier/", views.quiz_edit, name="quiz_edit"),
    path("quiz/gestion/<int:pk>/supprimer/", views.quiz_delete, name="quiz_delete"),

    path(
        "quiz/",
        views.quiz_list,
        name="quiz_list",
    ),
    path(
        "quiz/<int:pk>/commencer/",
        views.quiz_start,
        name="quiz_start",
    ),
    path(
        "quiz/tentative/<int:pk>/",
        views.quiz_take,
        name="quiz_take",
    ),
    path(
        "quiz/tentative/<int:pk>/resultat/",
        views.quiz_result,
        name="quiz_result",
    ),
    path(
    "quiz/corrections/",
    views.quiz_correction_list,
    name="quiz_correction_list",
),
path(
    "quiz/corrections/reponse/<int:pk>/",
    views.quiz_correct_answer,
    name="quiz_correct_answer",
),
    path(
        "quiz/resultats/",
        views.quiz_results_dashboard,
        name="quiz_results_dashboard",
    ),
    path("notifications/", views.notification_list, name="notification_list"),
    path("notifications/<int:pk>/", views.notification_open, name="notification_open"),
]

