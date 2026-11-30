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
]

