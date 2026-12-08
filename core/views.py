from io import BytesIO
from django.contrib.auth import get_user_model
from xml.sax.saxutils import escape
from django.contrib.auth.models import User
from django.http import HttpResponse, HttpResponseForbidden
from django.utils.http import url_has_allowed_host_and_scheme
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Sum, Count, Exists, OuterRef
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    Subject,
    Course,
    Exercise,
    PracticalWork,
    Announcement,
    ScheduleEvent,
    DiscussionTopic,
    DiscussionReply,
    DirectMessage,
    Contribution,
    Expense,
    WeeklyFee,
    GalleryImage,
    Publication,
    PublicationImage,
    PublicationLike,
    Quiz,
    Question,
    Choice,
    QuizAttempt,
    QuizAnswer,
)
from .forms import (
    RegisterForm,
    TopicForm,
    ReplyForm,
    DirectMessageForm,
    ProfileForm,
    PublicationForm,
    PublicationCommentForm,
    QuizAnswerGradingForm,
)

from .forms import (
    RegisterForm,
    TopicForm,
    ReplyForm,
    DirectMessageForm,
    ProfileForm,
    PublicationForm,
    PublicationCommentForm,
)

from .forms import QuizForm, QuestionForm, ChoiceForm, ChoiceInlineFormSetFactory
from .models import Notification
from .decorators import role_required


def home(request):
    context = {
        "subjects_count": Subject.objects.count(),
        "members_count": User.objects.filter(is_active=True).count(),
        "announcements": Announcement.objects.filter(
            published=True
        )[:4],
        "events": ScheduleEvent.objects.filter(
            starts_at__gte=timezone.now()
        )[:3],
    }

    return render(request, "core/home.html", context)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegisterForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)

        messages.success(request, "Votre compte a été créé.")

        return redirect("dashboard")

    return render(request, "core/register.html", {"form": form})


@login_required

def dashboard(request):
    unread = DirectMessage.objects.filter(
        recipient=request.user,
        read_at__isnull=True
    ).count()

   
    current_hour = timezone.localtime().hour

    if 5 <= current_hour < 12:
        greeting = "Bonjour"
    elif 12 <= current_hour < 18:
        greeting = "Bon après-midi"
    else:
        greeting = "Bonsoir"

    context = {
        "subjects_count": Subject.objects.count(),
        "courses_count": Course.objects.filter(
            published=True
        ).count(),
        "topics_count": DiscussionTopic.objects.count(),
        "unread": unread,
        "greeting": greeting,
        "announcements": Announcement.objects.filter(
            published=True
        )[:5],
        "events": ScheduleEvent.objects.filter(
            starts_at__gte=timezone.now()
        )[:5],
        "financial_dashboard": False,
    }

    profile = getattr(request.user, "member_profile", None)
    is_manager = (
        request.user.is_superuser
        or (profile and profile.role in ("ADMIN", "TREASURER"))
    )

    profile = getattr(request.user, "member_profile", None)
    is_manager = (
        request.user.is_superuser
        or (profile and profile.role in ("ADMIN", "TREASURER"))
    )

    if is_manager:
        today = timezone.localdate()
        current_month = today.replace(day=1)

        if current_month.month == 12:
            next_month = date(current_month.year + 1, 1, 1)
        else:
            next_month = date(
                current_month.year,
                current_month.month + 1,
                1
            )

        month_names = [
            "Janvier", "Février", "Mars", "Avril",
            "Mai", "Juin", "Juillet", "Août",
            "Septembre", "Octobre", "Novembre", "Décembre"
        ]

        monthly_data = []

        for offset in range(5, -1, -1):
            month_index = (
                current_month.year * 12
                + current_month.month - 1 - offset
            )
            year = month_index // 12
            month = month_index % 12 + 1

            start = date(year, month, 1)

            if month == 12:
                end = date(year + 1, 1, 1)
            else:
                end = date(year, month + 1, 1)

            income = (
                Contribution.objects.filter(
                    paid_on__gte=start,
                    paid_on__lt=end
                ).aggregate(total=Sum("amount"))["total"]
                or Decimal("0")
            )

            expenses = (
                Expense.objects.filter(
                    spent_on__gte=start,
                    spent_on__lt=end
                ).aggregate(total=Sum("amount"))["total"]
                or Decimal("0")
            )

            monthly_data.append({
                "label": f"{month_names[month - 1]} {year}",
                "income": income,
                "expenses": expenses,
                "balance": income - expenses,
            })

        maximum = max(
            [
                max(item["income"], item["expenses"])
                for item in monthly_data
            ],
            default=Decimal("0")
        )

        if maximum <= 0:
            maximum = Decimal("1")

        for item in monthly_data:
            item["income_width"] = float(
                item["income"] / maximum * 100
            )
            item["expenses_width"] = float(
                item["expenses"] / maximum * 100
            )

        current_data = monthly_data[-1]

        weekly_data = []

        for week in range(1, 5):
            amount = (
                Contribution.objects.filter(
                    paid_on__gte=current_month,
                    paid_on__lt=next_month,
                    motive=Contribution.WEEKLY,
                    weekly_fee__month=current_month,
                    weekly_fee__week_number=week,
                ).aggregate(total=Sum("amount"))["total"]
                or Decimal("0")
            )

            weekly_data.append({
                "label": f"Semaine {week}",
                "amount": amount,
            })

        weekly_maximum = max(
            (item["amount"] for item in weekly_data),
            default=Decimal("0")
        )

        if weekly_maximum <= 0:
            weekly_maximum = Decimal("1")

        for item in weekly_data:
            item["width"] = float(
                item["amount"] / weekly_maximum * 100
            )

        context.update({
            "financial_dashboard": True,
            "monthly_data": monthly_data,
            "weekly_data": weekly_data,
            "current_income": current_data["income"],
            "current_expenses": current_data["expenses"],
            "current_balance": current_data["balance"],
        })

    return render(request, "core/dashboard.html", context)
@login_required
def profile(request):
    profile = request.user.member_profile

    form = ProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=profile
    )

    if request.method == "POST" and form.is_valid():
        form.save()

        messages.success(request, "Profil mis à jour.")

        return redirect("profile")

    return render(request, "core/profile.html", {"form": form})


@login_required
def subjects(request):
    return render(
        request,
        "core/subjects.html",
        {"subjects": Subject.objects.all()}
    )


@login_required
def subject_detail(request, pk):
    subject = get_object_or_404(Subject, pk=pk)

    return render(request, "core/subject_detail.html", {
        "subject": subject,
        "courses": subject.courses.filter(published=True),
        "exercises": subject.exercises.filter(published=True),
        "practicals": subject.practicals.filter(published=True),
    })


@login_required
def courses(request):
    items = Course.objects.filter(
        published=True
    ).select_related("subject")

    return render(request, "core/courses.html", {
        "courses": items
    })


@login_required
def exercises(request):
    items = Exercise.objects.filter(
        published=True
    ).select_related("subject")

    return render(request, "core/exercises.html", {
        "items": items
    })


@login_required
def practicals(request):
    items = PracticalWork.objects.filter(
        published=True
    ).select_related("subject")

    return render(request, "core/practicals.html", {
        "items": items
    })


@login_required
def schedule(request):
    events = ScheduleEvent.objects.filter(
        starts_at__gte=timezone.now()
    ).select_related("subject")

    return render(request, "core/schedule.html", {
        "events": events
    })


@login_required
def announcements(request):
    items = Announcement.objects.filter(published=True)

    return render(request, "core/announcements.html", {
        "items": items
    })


@login_required
def topics(request):
    form = TopicForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        topic = form.save(commit=False)
        topic.author = request.user
        topic.save()

        messages.success(request, "Discussion publiée.")

        return redirect("topic_detail", pk=topic.pk)

    return render(request, "core/topics.html", {
        "topics": DiscussionTopic.objects.select_related(
            "author",
            "subject"
        ),
        "form": form,
    })


@login_required
def topic_detail(request, pk):
    topic = get_object_or_404(
        DiscussionTopic.objects.select_related(
            "author",
            "subject"
        ),
        pk=pk
    )

    form = ReplyForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        reply = form.save(commit=False)
        reply.topic = topic
        reply.author = request.user
        reply.save()

        topic.save()

        messages.success(request, "Réponse envoyée.")

        return redirect("topic_detail", pk=pk)

    return render(request, "core/topic_detail.html", {
        "topic": topic,
        "replies": topic.replies.select_related("author"),
        "form": form,
    })


@login_required
def inbox(request):
    received = DirectMessage.objects.filter(
        recipient=request.user
    ).select_related("sender")

    sent = DirectMessage.objects.filter(
        sender=request.user
    ).select_related("recipient")

    return render(request, "core/inbox.html", {
        "received": received,
        "sent": sent,
    })


@login_required
def conversation(request, username):
    other = get_object_or_404(User, username=username)

    if other == request.user:
        messages.error(
            request,
            "Vous ne pouvez pas ouvrir une conversation avec vous-même."
        )
        return redirect("inbox")

    thread = DirectMessage.objects.filter(
        sender__in=[request.user, other],
        recipient__in=[request.user, other]
    ).select_related("sender", "recipient")

    thread.filter(
        recipient=request.user,
        read_at__isnull=True
    ).update(read_at=timezone.now())

    form = DirectMessageForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        msg = form.save(commit=False)
        msg.sender = request.user
        msg.recipient = other
        msg.save()

        return redirect("conversation", username=username)

    return render(request, "core/conversation.html", {
        "other": other,
        "messages_list": thread,
        "form": form,
    })


@login_required
def member_list(request):
    members = User.objects.filter(
        is_active=True
    ).select_related(
        "member_profile"
    ).order_by(
        "first_name",
        "username"
    )

    return render(request, "core/members.html", {
        "members": members
    })

@login_required
def member_detail(request, username):
    member = get_object_or_404(
        User,
        username=username,
        is_active=True
    )

    member_profile = getattr(
        member,
        "member_profile",
        None
    )

    user_likes = PublicationLike.objects.filter(
        publication=OuterRef("pk"),
        user=request.user
    )

    publications = (
        Publication.objects
        .filter(author=member)
        .select_related("author")
        .prefetch_related(
            "images",
            "comments__author",
            "likes"
        )
        .annotate(
            user_liked=Exists(user_likes),
            likes_count=Count("likes", distinct=True),
            comments_count=Count("comments", distinct=True),
        )
        .order_by("-created_at")
    )

    return render(
        request,
        "core/member_detail.html",
        {
            "member": member,
            "member_profile": member_profile,
            "publications": publications,
        }
    )


@login_required
def finance(request):
    profile = getattr(request.user, "member_profile", None)
    privileged = (
        request.user.is_superuser
        or (profile and profile.role in ("ADMIN", "TREASURER"))
    )
    can_configure = (
        request.user.is_superuser
        or (profile and profile.role == "ADMIN")
    )

    month_value = request.GET.get("month", "")
    try:
        month_start = (
            date.fromisoformat(f"{month_value}-01")
            if month_value
            else timezone.localdate().replace(day=1)
        )
        month_start = month_start.replace(day=1)
    except (ValueError, TypeError):
        month_start = timezone.localdate().replace(day=1)

    if privileged:
        contributions = Contribution.objects.select_related(
            "member", "recorded_by", "weekly_fee"
        ).order_by("-paid_on")
        expenses = Expense.objects.select_related(
            "recorded_by"
        ).order_by("-spent_on")
    else:
        contributions = Contribution.objects.filter(
            member=request.user
        ).select_related("weekly_fee").order_by("-paid_on")
        expenses = Expense.objects.none()
    # Filtrage des op?rations selon le mois s?lectionn?
    contributions = contributions.filter(
        paid_on__year=month_start.year,
        paid_on__month=month_start.month,
    )
    expenses = expenses.filter(
        spent_on__year=month_start.year,
        spent_on__month=month_start.month,
    )

    # Recettes par cat?gorie
    weekly_contributions = contributions.filter(motive="WEEKLY")
    birthday_contributions = contributions.filter(motive="BIRTHDAY")
    support_contributions = contributions.filter(motive="SUPPORT")
    practice_contributions = contributions.filter(motive="PRACTICE")
    other_contributions = contributions.filter(motive="OTHER")

    def sum_amount(queryset):
        return queryset.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    weekly_total = sum_amount(weekly_contributions)
    birthday_total = sum_amount(birthday_contributions)
    support_total = sum_amount(support_contributions)
    practice_total = sum_amount(practice_contributions)
    other_total = sum_amount(other_contributions)

    # Total g?n?ral : toutes les recettes du mois
    total_in = sum_amount(contributions)

    # D?penses par cat?gorie
    support_expenses = expenses.filter(motive="SUPPORT")
    practice_expenses = expenses.filter(motive="PRACTICE")
    birthday_expenses = expenses.filter(motive="BIRTHDAY")
    other_expenses = expenses.exclude(
        motive__in=["SUPPORT", "PRACTICE", "BIRTHDAY"]
    )

    support_expenses_total = sum_amount(support_expenses)
    practice_expenses_total = sum_amount(practice_expenses)
    birthday_expenses_total = sum_amount(birthday_expenses)
    other_expenses_total = sum_amount(other_expenses)

    # Total g?n?ral : toutes les d?penses du mois
    total_out = sum_amount(expenses)

    fees = list(
        WeeklyFee.objects.filter(month=month_start).order_by("week_number")
    )
    fees_by_week = {fee.week_number: fee for fee in fees}

    fee_rows = [
        {
            "number": number,
            "fee": fees_by_week.get(number),
        }
        for number in range(1, 5)
    ]

    if privileged:
        students = User.objects.filter(
            is_active=True,
            member_profile__role="STUDENT",
        ).select_related("member_profile").order_by("username")
    else:
        students = [request.user]

    payment_query = Contribution.objects.filter(
        weekly_fee__month=month_start
    )
    if not privileged:
        payment_query = payment_query.filter(member=request.user)

    payment_totals = payment_query.values(
        "member_id", "weekly_fee_id"
    ).annotate(total=Sum("amount"))

    paid_by_member_fee = {
        (item["member_id"], item["weekly_fee_id"]): (
            item["total"] or Decimal("0")
        )
        for item in payment_totals
    }

    weekly_rows = []
    for student in students:
        weeks = []
        student_paid = Decimal("0")
        student_remaining = Decimal("0")

        for number in range(1, 5):
            fee = fees_by_week.get(number)
            if fee:
                paid = paid_by_member_fee.get(
                    (student.pk, fee.pk), Decimal("0")
                )
                remaining = max(fee.amount - paid, Decimal("0"))

                if paid <= 0:
                    status = "Impayé"
                elif paid < fee.amount:
                    status = "Partiellement payé"
                else:
                    status = "Payé"

                student_paid += paid
                student_remaining += remaining
            else:
                paid = Decimal("0")
                remaining = None
                status = "Non configuré"

            weeks.append({
                "number": number,
                "fee": fee,
                "expected": fee.amount if fee else None,
                "paid": paid,
                "remaining": remaining,
                "status": status,
            })

        weekly_rows.append({
            "member": student,
            "weeks": weeks,
            "total_paid": student_paid,
            "total_remaining": student_remaining,
        })

    payment_filter = request.GET.get("payment_status", "all")

    configured_weeks = len(fees)

    if payment_filter == "unpaid":
        weekly_rows = [
            row for row in weekly_rows
            if any(w["status"] == "Impayé" for w in row["weeks"])
        ]
    elif payment_filter == "partial":
        weekly_rows = [
            row for row in weekly_rows
            if any(w["status"] == "Partiellement payé" for w in row["weeks"])
        ]
    elif payment_filter == "paid":
        weekly_rows = [
            row for row in weekly_rows
            if configured_weeks > 0
            and all(
                w["status"] == "Payé"
                for w in row["weeks"]
                if w["fee"]
            )
        ]

    support_expenses = expenses.filter(motive="SUPPORT")
    practice_expenses = expenses.filter(motive="PRACTICE")
    birthday_expenses = expenses.filter(motive="BIRTHDAY")
    other_expenses = expenses.exclude(
        motive__in=["SUPPORT", "PRACTICE", "BIRTHDAY"]
    )

    return render(request, "core/finance.html", {
        "contributions": contributions,
        "weekly_contributions": weekly_contributions,
        "birthday_contributions": birthday_contributions,
        "support_contributions": support_contributions,
        "practice_contributions": practice_contributions,
        "other_contributions": other_contributions,
        "expenses": expenses,
        "support_expenses": support_expenses,
        "practice_expenses": practice_expenses,
        "birthday_expenses": birthday_expenses,
        "other_expenses": other_expenses,
        "total_in": total_in,
        "weekly_total": weekly_total,
        "birthday_total": birthday_total,
        "support_total": support_total,
        "practice_total": practice_total,
        "other_total": other_total,
        "support_expenses_total": support_expenses_total,
        "practice_expenses_total": practice_expenses_total,
        "birthday_expenses_total": birthday_expenses_total,
        "other_expenses_total": other_expenses_total,
        "total_out": total_out,
        "balance": total_in - total_out,
        "privileged": privileged,
        "weekly_rows": weekly_rows,
        "payment_filter": payment_filter,
        "month_value": month_start.strftime("%Y-%m"),
        "month_label": month_start.strftime("%m/%Y"),
        "fees": fees,
        "fee_rows": fee_rows,
        "can_configure": can_configure,
    })

@login_required
@role_required("ADMIN")
def configure_weekly_fee(request):
    from .forms_finance import WeeklyFeeForm
    from .models import Notification

    existing = None

    if request.method == "POST":
        try:
            month_raw = request.POST.get("month", "")
            week_raw = request.POST.get("week_number", "")

            if month_raw and week_raw:
                month_start = date.fromisoformat(
                    month_raw
                ).replace(day=1)

                existing = WeeklyFee.objects.filter(
                    month=month_start,
                    week_number=int(week_raw),
                ).first()

        except (ValueError, TypeError):
            existing = None

    form = WeeklyFeeForm(
        request.POST or None,
        instance=existing,
    )

    if request.method == "POST" and form.is_valid():
        month_start = form.cleaned_data["month"].replace(day=1)
        week_number = form.cleaned_data["week_number"]

        previous_amount = existing.amount if existing else None

        fee = form.save(commit=False)
        fee.month = month_start
        fee.set_by = request.user
        fee.save()

        if (
            previous_amount is not None
            and previous_amount != fee.amount
        ):
            UserModel = get_user_model()

            recipients = UserModel.objects.filter(
                is_active=True
            ).exclude(pk=request.user.pk)

            Notification.objects.bulk_create([
                Notification(
                    recipient=user,
                    actor=request.user,
                    message=(
                        f"Le montant de la cotisation de la semaine "
                        f"{week_number} ({month_start:%m/%Y}) "
                        f"est passé de {previous_amount} FC "
                        f"à {fee.amount} FC."
                    ),
                    target_url=f"/caisse/?month={month_start:%Y-%m}",
                )
                for user in recipients
            ])

        messages.success(
            request,
            "Montant hebdomadaire configuré avec succès."
        )

        return redirect(
            f"/caisse/?month={month_start.strftime('%Y-%m')}"
        )

    return render(request, "core/finance_form.html", {
        "form": form,
        "title": "Configurer un montant hebdomadaire",
    })

@login_required
@role_required("ADMIN", "TREASURER")
def record_contribution(request):
    from .forms_finance import ContributionForm

    initial = {}
    weekly_fee_id = request.GET.get("weekly_fee")

    if weekly_fee_id:
        fee = WeeklyFee.objects.filter(pk=weekly_fee_id).first()
        if fee:
            initial = {
                "weekly_fee": fee.pk,
                "amount": fee.amount,
            }

    form = ContributionForm(
        request.POST or None,
        initial=initial,
    )

    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.recorded_by = request.user

        if item.weekly_fee:
            fee = item.weekly_fee
            item.period = (
                f"{fee.month.strftime('%m/%Y')} - "
                f"Semaine {fee.week_number}"
            )

        item.save()

        messages.success(
            request,
            f"Cotisation enregistrée. Reçu : {item.receipt_number}"
        )

        if item.weekly_fee:
            return redirect(
                f"/caisse/?month={item.weekly_fee.month.strftime('%Y-%m')}"
            )
        return redirect("finance")

    return render(request, "core/finance_form.html", {
        "form": form,
        "title": "Enregistrer une cotisation",
    })



@login_required
def contribution_receipt_pdf(request, pk):
    item = get_object_or_404(
        Contribution.objects.select_related(
            "member",
            "weekly_fee",
            "recorded_by",
        ),
        pk=pk,
    )

    # Seuls les administrateurs et trésoriers peuvent
    # télécharger tous les reçus.
    profile = getattr(request.user, "member_profile", None)

    privileged = (
        request.user.is_superuser
        or (
            profile is not None
            and profile.role in ("ADMIN", "TREASURER")
        )
    )

    # Un étudiant ne peut consulter que son propre reçu.
    if not privileged and item.member_id != request.user.pk:
        return HttpResponseForbidden(
            "Vous n'avez pas accès à ce reçu."
        )

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Reçu {item.receipt_number}",
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReceiptTitle",
        parent=styles["Title"],
        fontSize=20,
        leading=24,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#17365D"),
        spaceAfter=8,
    )

    subtitle_style = ParagraphStyle(
        "ReceiptSubtitle",
        parent=styles["Normal"],
        fontSize=11,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#555555"),
        spaceAfter=18,
    )

    normal_style = styles["BodyText"]

    member = item.member
    member_profile = getattr(member, "member_profile", None)

    member_name = (
        member.get_full_name().strip()
        or member.username
    )

    matricule = (
        member_profile.matricule
        if member_profile and member_profile.matricule
        else "Non renseigné"
    )

    recorder_name = (
        item.recorded_by.get_full_name().strip()
        or item.recorded_by.username
    )

    if item.weekly_fee:
        period = (
            f"{item.weekly_fee.month.strftime('%m/%Y')} "
            f"- Semaine {item.weekly_fee.week_number}"
        )
    else:
        period = item.period or "Non précisée"

    def cell(label, value):
        return [
            Paragraph(f"<b>{escape(str(label))}</b>", normal_style),
            Paragraph(escape(str(value or "—")), normal_style),
        ]

    rows = [
        cell("Numéro du reçu", item.receipt_number),
        cell("Nom du membre", member_name),
        cell("Matricule", matricule),
        cell("Motif du paiement", item.get_motive_display()),
        cell("Période concernée", period),
        cell("Date du paiement", item.paid_on.strftime("%d/%m/%Y")),
        cell("Montant payé", f"{item.amount:,.2f} FC"),
        cell("Paiement enregistré par", recorder_name),
    ]

    story = [
        Paragraph("AMIS DU SAVOIR", title_style),
        Paragraph("REÇU DE COTISATION", subtitle_style),
        Spacer(1, 5 * mm),
    ]

    receipt_table = Table(
        rows,
        colWidths=[48 * mm, 112 * mm],
    )

    receipt_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1),
             colors.HexColor("#EAF0F7")),
            ("GRID", (0, 0), (-1, -1), 0.5,
             colors.HexColor("#D5DDE8")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ])
    )

    story.append(receipt_table)

    if item.note:
        story.extend([
            Spacer(1, 8 * mm),
            Paragraph(
                f"<b>Observation :</b> {escape(item.note)}",
                normal_style,
            ),
        ])

    story.extend([
        Spacer(1, 20 * mm),
        Paragraph(
            "Merci pour votre contribution.",
            ParagraphStyle(
                "Thanks",
                parent=normal_style,
                alignment=TA_CENTER,
                fontSize=11,
                textColor=colors.HexColor("#17365D"),
            ),
        ),
        Spacer(1, 15 * mm),
        Paragraph(
            "Amis du Savoir — Communauté L2",
            ParagraphStyle(
                "Footer",
                parent=normal_style,
                alignment=TA_CENTER,
                fontSize=9,
                textColor=colors.grey,
            ),
        ),
    ])

    document.build(story)

    pdf = buffer.getvalue()
    buffer.close()

    safe_number = "".join(
        character
        for character in str(item.receipt_number)
        if character.isalnum() or character in "-_"
    ) or str(item.pk)

    response = HttpResponse(
        pdf,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        f'attachment; filename="recu-{safe_number}.pdf"'
    )

    return response
@login_required
@role_required("ADMIN", "TREASURER")
def edit_contribution(request, pk):
    from .forms_finance import ContributionForm

    item = get_object_or_404(Contribution, pk=pk)
    form = ContributionForm(request.POST or None, instance=item)

    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)

        if item.weekly_fee:
            fee = item.weekly_fee
            item.period = (
                f"{fee.month.strftime('%m/%Y')} - "
                f"Semaine {fee.week_number}"
            )
        else:
            item.period = ""

        item.save()
        messages.success(request, "Cotisation modifiee avec succes.")

        if item.weekly_fee:
            return redirect(
                f"/caisse/?month={item.weekly_fee.month.strftime('%Y-%m')}"
            )
        return redirect("finance")

    return render(request, "core/finance_form.html", {
        "form": form,
        "title": "Modifier une cotisation",
    })


@login_required
@role_required("ADMIN", "TREASURER")
def delete_contribution(request, pk):
    item = get_object_or_404(Contribution, pk=pk)

    if request.method == "POST":
        month = item.weekly_fee.month if item.weekly_fee else None
        item.delete()
        messages.success(request, "Cotisation supprimee.")

        if month:
            return redirect(f"/caisse/?month={month.strftime('%Y-%m')}")
        return redirect("finance")

    return render(request, "core/confirm_delete.html", {
        "title": "Supprimer une cotisation",
        "object_label": "la cotisation",
        "object_description": (
            f"Recu : {item.receipt_number} | "
            f"Montant : {item.amount} FC"
        ),
        "cancel_url": "finance",
    })

@login_required
@role_required("ADMIN", "TREASURER")
def record_expense(request):
    from .forms_finance import ExpenseForm

    form = ExpenseForm(
        request.POST or None,
        request.FILES or None
    )

    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.recorded_by = request.user
        item.save()

        messages.success(request, "Dépense enregistrée.")

        return redirect("finance")

    return render(request, "core/finance_form.html", {
        "form": form,
        "title": "Enregistrer une dépense",
    })




@login_required
@role_required("ADMIN", "TREASURER")
def edit_expense(request, pk):
    from .forms_finance import ExpenseForm

    item = get_object_or_404(Expense, pk=pk)
    form = ExpenseForm(
        request.POST or None,
        request.FILES or None,
        instance=item,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Depense modifiee avec succes.")
        return redirect("finance")

    return render(request, "core/finance_form.html", {
        "form": form,
        "title": "Modifier une depense",
    })


@login_required
@role_required("ADMIN", "TREASURER")
def delete_expense(request, pk):
    item = get_object_or_404(Expense, pk=pk)

    if request.method == "POST":
        item.delete()
        messages.success(request, "Depense supprimee.")
        return redirect("finance")

    return render(request, "core/confirm_delete.html", {
        "title": "Supprimer une depense",
        "object_label": "la depense",
        "object_description": (
            f"{item.description} | Montant : {item.amount} FC"
        ),
        "cancel_url": "finance",
    })

@login_required
def gallery(request):
    return render(request, "core/gallery.html", {
        "images": GalleryImage.objects.all()
    })


# ==========================================
# FIL D'ACTUALITÉ
# ==========================================

@login_required
def feed(request):
    form = PublicationForm(request.POST or None)

    if request.method == "POST":
        images = request.FILES.getlist("images")

        if len(images) > 5:
            messages.error(
                request,
                "Vous pouvez ajouter au maximum 5 photos."
            )

        elif any(
            not image.content_type.startswith("image/")
            or image.size > 5 * 1024 * 1024
            for image in images
        ):
            messages.error(
                request,
                "Chaque fichier doit être une image de 5 Mo maximum."
            )

        elif form.is_valid():
            content = form.cleaned_data.get("content", "").strip()

            if not content and not images:
                messages.error(
                    request,
                    "Ajoutez un texte ou au moins une photo."
                )

            else:
                with transaction.atomic():
                    publication = form.save(commit=False)
                    publication.author = request.user
                    publication.save()

                    for image in images:
                        PublicationImage.objects.create(
                            publication=publication,
                            image=image
                        )

                messages.success(
                    request,
                    "Votre publication a été ajoutée."
                )

                return redirect("feed")

    user_likes = PublicationLike.objects.filter(
        publication=OuterRef("pk"),
        user=request.user
    )

    publications = (
        Publication.objects
        .select_related("author")
        .prefetch_related(
            "images",
            "comments__author",
            "likes"
        )
        .annotate(
            user_liked=Exists(user_likes),
            likes_count=Count("likes", distinct=True),
            comments_count=Count("comments", distinct=True),
        )
        .order_by("-created_at")
    )

    return render(request, "core/feed.html", {
        "form": form,
        "publications": publications,
    })



def publication_redirect(request):
    next_url = request.POST.get("next", "")

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)

    return redirect("feed")


@login_required
@require_POST
def publication_comment(request, pk):
    publication = get_object_or_404(Publication, pk=pk)

    form = PublicationCommentForm(request.POST)

    if form.is_valid():
        comment = form.save(commit=False)
        comment.publication = publication
        comment.author = request.user
        comment.save()
        messages.success(request, "Commentaire publi?.")
    else:
        messages.error(
            request,
            "Le commentaire ne peut pas ?tre vide."
        )

    return publication_redirect(request)


@login_required
@require_POST
def publication_like(request, pk):
    publication = get_object_or_404(Publication, pk=pk)

    like = PublicationLike.objects.filter(
        publication=publication,
        user=request.user
    ).first()

    if like:
        like.delete()
    else:
        PublicationLike.objects.create(
            publication=publication,
            user=request.user
        )

    return publication_redirect(request)


@login_required
@role_required("ADMIN", "TREASURER")
def monthly_finance_pdf(request):
    from django.db.models import Sum
    from reportlab.lib.pagesizes import landscape

    # Récupérer le mois sélectionné
    month_value = request.GET.get("month", "")

    try:
        month_start = (
            date.fromisoformat(f"{month_value}-01")
            if month_value
            else timezone.localdate().replace(day=1)
        )
        month_start = month_start.replace(day=1)
    except (ValueError, TypeError):
        month_start = timezone.localdate().replace(day=1)

    # Déterminer le premier jour du mois suivant
    if month_start.month == 12:
        next_month = date(month_start.year + 1, 1, 1)
    else:
        next_month = date(
            month_start.year,
            month_start.month + 1,
            1,
        )

    # Récupérer les recettes et les dépenses du mois
    contributions = list(
        Contribution.objects.filter(
            paid_on__gte=month_start,
            paid_on__lt=next_month,
        ).select_related(
            "member",
            "member__member_profile",
            "recorded_by",
            "weekly_fee",
        ).order_by("paid_on", "id")
    )

    expenses = list(
        Expense.objects.filter(
            spent_on__gte=month_start,
            spent_on__lt=next_month,
        ).select_related(
            "recorded_by",
        ).order_by("spent_on", "id")
    )

    # Calculer les totaux
    total_income = (
        Contribution.objects.filter(
            paid_on__gte=month_start,
            paid_on__lt=next_month,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )

    weekly_income = (
        Contribution.objects.filter(
            paid_on__gte=month_start,
            paid_on__lt=next_month,
            motive=Contribution.WEEKLY,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )

    other_income = total_income - weekly_income

    total_expenses = (
        Expense.objects.filter(
            spent_on__gte=month_start,
            spent_on__lt=next_month,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )

    balance = total_income - total_expenses

    # Préparer le document PDF
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Rapport financier {month_start:%m-%Y}",
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "MonthlyTitle",
        parent=styles["Title"],
        fontSize=19,
        leading=23,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#17365D"),
        spaceAfter=5,
    )

    subtitle_style = ParagraphStyle(
        "MonthlySubtitle",
        parent=styles["Normal"],
        fontSize=11,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#555555"),
        spaceAfter=15,
    )

    section_style = ParagraphStyle(
        "MonthlySection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#17365D"),
        spaceBefore=12,
        spaceAfter=7,
    )

    cell_style = ParagraphStyle(
        "MonthlyCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9,
    )

    header_style = ParagraphStyle(
        "MonthlyHeader",
        parent=cell_style,
        textColor=colors.white,
        fontName="Helvetica-Bold",
    )

    def pdf_cell(value, style=cell_style):
        return Paragraph(
            escape(str(value if value is not None else "—")),
            style,
        )

    def money(value):
        return f"{value:,.2f} FC"

    story = [
        Paragraph("AMIS DU SAVOIR", title_style),
        Paragraph(
            f"RAPPORT FINANCIER MENSUEL - {month_start:%m/%Y}",
            subtitle_style,
        ),
        Paragraph(
            f"Date de génération : "
            f"{timezone.localdate():%d/%m/%Y}",
            styles["Normal"],
        ),
        Spacer(1, 8),
        Paragraph("1. RÉSUMÉ FINANCIER", section_style),
    ]

    summary_data = [
        ["Indicateur", "Montant"],
        ["Cotisations hebdomadaires", money(weekly_income)],
        ["Autres recettes", money(other_income)],
        ["TOTAL DES RECETTES", money(total_income)],
        ["TOTAL DES DÉPENSES", money(total_expenses)],
        ["SOLDE DU MOIS", money(balance)],
    ]

    summary_table = Table(
        [
            [pdf_cell(value, header_style if index == 0 else cell_style)
             for value in row]
            for index, row in enumerate(summary_data)
        ],
        colWidths=[105 * mm, 55 * mm],
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#17365D")),
        ("BACKGROUND", (0, 3), (-1, 3),
         colors.HexColor("#EAF0F7")),
        ("BACKGROUND", (0, 5), (-1, 5),
         colors.HexColor("#DCEFE2")),
        ("GRID", (0, 0), (-1, -1), 0.5,
         colors.HexColor("#D5DDE8")),
        ("FONTNAME", (0, 3), (-1, 5), "Helvetica-Bold"),
        ("PADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    story.append(summary_table)

    # Détail des recettes
    story.append(
        Paragraph("2. DÉTAIL DES RECETTES", section_style)
    )

    revenue_data = [[
        "Date",
        "N° reçu",
        "Membre",
        "Matricule",
        "Motif",
        "Période",
        "Montant",
        "Enregistré par",
    ]]

    for item in contributions:
        member_profile = getattr(
            item.member,
            "member_profile",
            None,
        )

        member_name = (
            item.member.get_full_name().strip()
            or item.member.username
        )

        matricule = (
            member_profile.matricule
            if member_profile and member_profile.matricule
            else "Non renseigné"
        )

        recorder_name = (
            item.recorded_by.get_full_name().strip()
            or item.recorded_by.username
        )

        if item.weekly_fee:
            period = (
                f"{item.weekly_fee.month:%m/%Y} "
                f"- Semaine {item.weekly_fee.week_number}"
            )
        else:
            period = item.period or "Non précisée"

        revenue_data.append([
            pdf_cell(item.paid_on.strftime("%d/%m/%Y")),
            pdf_cell(item.receipt_number),
            pdf_cell(member_name),
            pdf_cell(matricule),
            pdf_cell(item.get_motive_display()),
            pdf_cell(period),
            pdf_cell(money(item.amount)),
            pdf_cell(recorder_name),
        ])

    if not contributions:
        revenue_data.append([
            pdf_cell("Aucune recette enregistrée pour ce mois."),
            "", "", "", "", "", "", "",
        ])

    revenue_table = Table(
        revenue_data,
        colWidths=[
            19 * mm, 23 * mm, 38 * mm, 25 * mm,
            31 * mm, 35 * mm, 27 * mm, 35 * mm,
        ],
        repeatRows=1,
        splitByRow=1,
    )

    revenue_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#17365D")),
        ("GRID", (0, 0), (-1, -1), 0.4,
         colors.HexColor("#D5DDE8")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F5F7FA")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))

    story.append(revenue_table)

    story.append(
        Paragraph("3. DÉTAIL DES DÉPENSES", section_style)
    )

    expense_data = [[
        "Date",
        "Motif",
        "Description",
        "Montant",
        "Enregistré par",
    ]]

    for item in expenses:
        recorder_name = (
            item.recorded_by.get_full_name().strip()
            or item.recorded_by.username
        )

        expense_data.append([
            pdf_cell(item.spent_on.strftime("%d/%m/%Y")),
            pdf_cell(item.motive),
            pdf_cell(item.description),
            pdf_cell(money(item.amount)),
            pdf_cell(recorder_name),
        ])

    if not expenses:
        expense_data.append([
            pdf_cell("Aucune dépense enregistrée pour ce mois."),
            "", "", "", "",
        ])

    expense_table = Table(
        expense_data,
        colWidths=[
            25 * mm,
            35 * mm,
            100 * mm,
            30 * mm,
            43 * mm,
        ],
        repeatRows=1,
        splitByRow=1,
    )

    expense_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#17365D")),
        ("GRID", (0, 0), (-1, -1), 0.4,
         colors.HexColor("#D5DDE8")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F5F7FA")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

    story.append(expense_table)

    # Signatures
    story.extend([
        Spacer(1, 20 * mm),
        Paragraph(
            "4. VALIDATION DU RAPPORT",
            section_style,
        ),
        Spacer(1, 8 * mm),
    ])

    signatures = Table(
        [[
            "Signature du trésorier",
            "Signature du responsable",
        ], [
            " ",
            " ",
        ]],
        colWidths=[120 * mm, 120 * mm],
        rowHeights=[10 * mm, 25 * mm],
    )

    signatures.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5,
         colors.HexColor("#D5DDE8")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ]))

    story.append(signatures)

    document.build(story)

    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(
        pdf,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        f'attachment; filename="rapport-financier-'
        f'{month_start:%Y-%m}.pdf"'
    )

    return response

# ============================================================
# MODULE QUIZ - ESPACE ETUDIANT
# ============================================================

@login_required

@login_required
@role_required("ADMIN")
def quiz_manage(request):
    quizzes = Quiz.objects.select_related("subject").annotate(
        question_count=Count("questions"),
        attempt_count=Count("attempts", distinct=True),
    )
    return render(request, "core/quiz_manage.html", {"quizzes": quizzes})



@login_required
@role_required("ADMIN")
def quiz_detail(request, pk):
    quiz = get_object_or_404(
        Quiz.objects.select_related("subject").prefetch_related(
            "questions__choices"
        ),
        pk=pk,
    )

    if quiz.attempts.exists() and request.method == "POST":
        messages.error(
            request,
            "Ce quiz est verrouille : une tentative existe deja."
        )
        return redirect("quiz_detail", pk=quiz.pk)

    questions = list(quiz.questions.all())
    formsets = []

    for question in questions:
        if question.question_type == Question.TYPE_MCQ:
            formset = ChoiceInlineFormSetFactory(
                request.POST or None,
                instance=question,
                prefix=f"choices-{question.pk}",
            )
            question.choice_formset = formset
            formsets.append(formset)

    if request.method == "POST" and not quiz.attempts.exists():
        validity = [formset.is_valid() for formset in formsets]

        if all(validity) and formsets:
            with transaction.atomic():
                locked_quiz = Quiz.objects.select_for_update().get(pk=quiz.pk)

                if locked_quiz.attempts.exists():
                    messages.error(
                        request,
                        "Enregistrement refuse : une tentative existe."
                    )
                else:
                    for formset in formsets:
                        formset.save()

                    messages.success(
                        request,
                        "Les choix des questions ont ete enregistres."
                    )
                    return redirect("quiz_detail", pk=quiz.pk)

    return render(request, "core/quiz_detail.html", {
        "quiz": quiz,
        "questions": questions,
        "has_attempts": quiz.attempts.exists(),
    })


@login_required
@role_required("ADMIN")
def question_create(request, quiz_pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk)

    if quiz.attempts.exists():
        messages.error(request, "Ce quiz a deja des tentatives. Sa structure est verrouillee.")
        return redirect("quiz_detail", pk=quiz.pk)

    form = QuestionForm(request.POST or None)
    form.fields["quiz"].queryset = Quiz.objects.filter(pk=quiz.pk)

    if request.method == "POST" and form.is_valid():
        question = form.save()
        messages.success(request, "Question ajoutee.")
        return redirect("quiz_detail", pk=quiz.pk)

    return render(request, "core/question_form.html", {
        "form": form,
        "quiz": quiz,
        "page_title": "Ajouter une question",
    })


@login_required
@role_required("ADMIN")
def question_edit(request, quiz_pk, pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk)
    question = get_object_or_404(Question, pk=pk, quiz=quiz)

    if quiz.attempts.exists():
        messages.error(request, "Ce quiz a deja des tentatives. Sa structure est verrouillee.")
        return redirect("quiz_detail", pk=quiz.pk)

    form = QuestionForm(request.POST or None, instance=question)
    form.fields["quiz"].queryset = Quiz.objects.filter(pk=quiz.pk)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Question modifiee.")
        return redirect("quiz_detail", pk=quiz.pk)

    return render(request, "core/question_form.html", {
        "form": form,
        "quiz": quiz,
        "page_title": "Modifier une question",
    })


@login_required
@role_required("ADMIN")
@require_POST
def question_delete(request, quiz_pk, pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk)
    question = get_object_or_404(Question, pk=pk, quiz=quiz)

    if quiz.attempts.exists() or question.student_answers.exists():
        messages.error(request, "Suppression refusee : cette question est liee a une evaluation deja commencee ou envoyee.")
    else:
        question.delete()
        messages.success(request, "Question supprimee.")

    return redirect("quiz_detail", pk=quiz.pk)


@login_required
@role_required("ADMIN")
def choice_create(request, quiz_pk, question_pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk)
    question = get_object_or_404(Question, pk=question_pk, quiz=quiz)

    if question.question_type != Question.TYPE_MCQ:
        messages.error(request, "Les choix sont reserves aux questions QCM.")
        return redirect("quiz_detail", pk=quiz.pk)

    if quiz.attempts.exists():
        messages.error(request, "Ce quiz a deja des tentatives. Sa structure est verrouillee.")
        return redirect("quiz_detail", pk=quiz.pk)

    form = ChoiceForm(request.POST or None, initial={"question": question})
    form.fields["question"].queryset = Question.objects.filter(pk=question.pk)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Choix ajoute.")
        return redirect("quiz_detail", pk=quiz.pk)

    return render(request, "core/choice_form.html", {
        "form": form,
        "quiz": quiz,
        "question": question,
        "page_title": "Ajouter un choix",
    })


@login_required
@role_required("ADMIN")
def choice_edit(request, quiz_pk, question_pk, pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk)
    question = get_object_or_404(Question, pk=question_pk, quiz=quiz)
    choice = get_object_or_404(Choice, pk=pk, question=question)

    if quiz.attempts.exists():
        messages.error(request, "Ce quiz a deja des tentatives. Sa structure est verrouillee.")
        return redirect("quiz_detail", pk=quiz.pk)

    form = ChoiceForm(request.POST or None, instance=choice)
    form.fields["question"].queryset = Question.objects.filter(pk=question.pk)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Choix modifie.")
        return redirect("quiz_detail", pk=quiz.pk)

    return render(request, "core/choice_form.html", {
        "form": form,
        "quiz": quiz,
        "question": question,
        "page_title": "Modifier un choix",
    })


@login_required
@role_required("ADMIN")
@require_POST
def choice_delete(request, quiz_pk, question_pk, pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk)
    question = get_object_or_404(Question, pk=question_pk, quiz=quiz)
    choice = get_object_or_404(Choice, pk=pk, question=question)

    if quiz.attempts.exists() or choice.selected_answers.exists():
        messages.error(request, "Suppression refusee : ce choix est lie a une evaluation deja commencee ou envoyee.")
    else:
        choice.delete()
        messages.success(request, "Choix supprime.")

    return redirect("quiz_detail", pk=quiz.pk)


@login_required
@role_required("ADMIN")
def quiz_create(request):
    form = QuizForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        quiz = form.save(commit=False)
        quiz.created_by = request.user
        quiz.save()

        if quiz.published:
            recipients = get_user_model().objects.filter(
                is_active=True,
                member_profile__role="STUDENT",
            ).exclude(pk=request.user.pk)

            Notification.objects.bulk_create([
                Notification(
                    recipient=user,
                    actor=request.user,
                    message=f"Un nouveau quiz est disponible : {quiz.title}.",
                    target_url="/quiz/",
                )
                for user in recipients
            ])

        messages.success(request, "Le quiz a été créé.")
        return redirect("quiz_manage")

    return render(request, "core/quiz_form.html", {
        "form": form,
        "page_title": "Créer un quiz",
    })


@login_required
@role_required("ADMIN")
def quiz_edit(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)
    was_published = quiz.published
    form = QuizForm(request.POST or None, instance=quiz)

    if request.method == "POST" and form.is_valid():
        quiz = form.save()

        if quiz.published and not was_published:
            recipients = get_user_model().objects.filter(
                is_active=True,
                member_profile__role="STUDENT",
            ).exclude(pk=request.user.pk)

            Notification.objects.bulk_create([
                Notification(
                    recipient=user,
                    actor=request.user,
                    message=f"Un nouveau quiz est disponible : {quiz.title}.",
                    target_url="/quiz/",
                )
                for user in recipients
            ])

        messages.success(request, "Le quiz a été modifié.")
        return redirect("quiz_manage")

    return render(request, "core/quiz_form.html", {
        "form": form,
        "page_title": "Modifier le quiz",
        "quiz": quiz,
    })


@login_required
@role_required("ADMIN")
def quiz_delete(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)

    if request.method == "POST":
        if quiz.attempts.exists():
            messages.error(
                request,
                "Ce quiz possède déjà des tentatives. Il ne peut pas être supprimé."
            )
            return redirect("quiz_manage")

        quiz.delete()
        messages.success(request, "Le quiz a été supprimé.")
        return redirect("quiz_manage")

    return render(request, "core/quiz_delete.html", {"quiz": quiz})


def quiz_list(request):
    now = timezone.now()

    quizzes = Quiz.objects.filter(
        published=True
    ).select_related("subject")

    for quiz in quizzes:
        attempts = QuizAttempt.objects.filter(
            quiz=quiz,
            student=request.user
        )

        quiz.attempts_used = attempts.count()

        # Dernière tentative de cet étudiant
        quiz.latest_attempt = attempts.order_by(
            "-started_at"
        ).first()

        quiz.can_start = (
            (quiz.available_from is None or quiz.available_from <= now)
            and
            (quiz.available_until is None or quiz.available_until > now)
            and
            (
                quiz.attempts_limit is None
                or quiz.attempts_used < quiz.attempts_limit
            )
        )

        quiz.has_started = attempts.filter(
            status=QuizAttempt.STATUS_IN_PROGRESS
        ).exists()

    return render(
        request,
        "core/quiz_list.html",
        {"quizzes": quizzes}
    )
@login_required
@require_POST
def quiz_start(request, pk):
    quiz = get_object_or_404(
        Quiz,
        pk=pk,
        published=True
    )

    now = timezone.now()

    if quiz.available_from and now < quiz.available_from:
        messages.error(request, "Ce quiz n'est pas encore disponible.")
        return redirect("quiz_list")

    if quiz.available_until and now >= quiz.available_until:
        messages.error(request, "La période de ce quiz est terminée.")
        return redirect("quiz_list")

    existing = QuizAttempt.objects.filter(
        quiz=quiz,
        student=request.user,
        status=QuizAttempt.STATUS_IN_PROGRESS
    ).order_by("-started_at").first()

    if existing:
        deadline = existing.started_at + timedelta(
            minutes=quiz.duration_minutes
        )

        if now < deadline:
            return redirect("quiz_take", pk=existing.pk)

        _finalize_quiz_attempt(existing, None)
        
    attempts_used = QuizAttempt.objects.filter(
        quiz=quiz,
        student=request.user
    ).count()

    if (
        quiz.attempts_limit is not None
        and attempts_used >= quiz.attempts_limit
    ):
        messages.error(request, "Vous avez atteint votre limite de tentatives.")
        return redirect("quiz_list")

    questions = quiz.questions.all()

    if not questions.exists():
        messages.error(request, "Ce quiz ne contient aucune question.")
        return redirect("quiz_list")

    for question in questions.prefetch_related("choices"):
        if question.question_type == Question.TYPE_MCQ:
            choices = list(question.choices.all())
            if len(choices) < 2 or sum(1 for choice in choices if choice.is_correct) != 1:
                messages.error(
                    request,
                    "Ce quiz contient un QCM incomplet. Contactez l'administrateur."
                )
                return redirect("quiz_list")

        elif question.question_type == Question.TYPE_TRUE_FALSE:
            if question.correct_boolean is None:
                messages.error(
                    request,
                    "Ce quiz contient une question vrai ou faux incomplète."
                )
                return redirect("quiz_list")

    max_score = sum(
        (question.points for question in questions),
        Decimal("0.00")
    )

    attempt = QuizAttempt.objects.create(
        quiz=quiz,
        student=request.user,
        max_score=max_score
    )

    return redirect("quiz_take", pk=attempt.pk)


def _finalize_quiz_attempt(attempt, posted_data):
    if attempt.status != QuizAttempt.STATUS_IN_PROGRESS:
        return

    total_score = Decimal("0.00")
    pending_review = False

    with transaction.atomic():
        questions = attempt.quiz.questions.prefetch_related(
            "choices"
        ).all()

        for question in questions:
            answer_data = {
                "selected_choice": None,
                "boolean_answer": None,
                "written_answer": "",
                "awarded_points": Decimal("0.00"),
            }

            raw_answer = (
                posted_data.get(f"question_{question.pk}", "")
                if posted_data is not None
                else ""
            )

            if question.question_type == Question.TYPE_MCQ:
                choice = question.choices.filter(
                    pk=raw_answer
                ).first() if raw_answer else None

                if choice:
                    answer_data["selected_choice"] = choice
                    if choice.is_correct:
                        answer_data["awarded_points"] = question.points

            elif question.question_type == Question.TYPE_TRUE_FALSE:
                if raw_answer == "true":
                    answer_data["boolean_answer"] = True
                elif raw_answer == "false":
                    answer_data["boolean_answer"] = False

                if (
                    answer_data["boolean_answer"] is not None
                    and answer_data["boolean_answer"] == question.correct_boolean
                ):
                    answer_data["awarded_points"] = question.points

            elif question.question_type == Question.TYPE_WRITTEN:
                written = str(raw_answer).strip()
                answer_data["written_answer"] = written

                if written:
                    answer_data["awarded_points"] = None
                    pending_review = True

            QuizAnswer.objects.update_or_create(
                attempt=attempt,
                question=question,
                defaults=answer_data
            )

            if answer_data["awarded_points"] is not None:
                total_score += answer_data["awarded_points"]

        attempt.score = total_score
        attempt.max_score = sum(
            (q.points for q in questions),
            Decimal("0.00")
        )
        attempt.submitted_at = timezone.now()

        if pending_review:
            attempt.status = QuizAttempt.STATUS_PENDING
            attempt.graded_at = None
        else:
            attempt.status = QuizAttempt.STATUS_GRADED
            attempt.graded_at = timezone.now()

        attempt.save()

        if attempt.status == QuizAttempt.STATUS_GRADED:
            Notification.objects.create(
                recipient=attempt.student,
                actor=None,
                message=f"Votre évaluation « {attempt.quiz.title} » est corrigée. Votre résultat est disponible.",
                target_url=f"/quiz/tentative/{attempt.pk}/resultat/",
            )


@login_required
def quiz_take(request, pk):
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related("quiz"),
        pk=pk,
        student=request.user
    )

    if attempt.status != QuizAttempt.STATUS_IN_PROGRESS:
        return redirect("quiz_result", pk=attempt.pk)

    now = timezone.now()
    deadline = attempt.started_at + timedelta(
        minutes=attempt.quiz.duration_minutes
    )

    if request.method == "POST":
        if now >= deadline:
            _finalize_quiz_attempt(attempt, None)
            messages.warning(
                request,
                "Le temps est écoulé. Votre quiz a été soumis."
            )
        else:
            _finalize_quiz_attempt(attempt, request.POST)

        return redirect("quiz_result", pk=attempt.pk)

    if now >= deadline:
        _finalize_quiz_attempt(attempt, None)
        messages.warning(
            request,
            "Le temps est écoulé. Votre quiz a été soumis."
        )
        return redirect("quiz_result", pk=attempt.pk)

    remaining_seconds = max(
        0,
        int((deadline - now).total_seconds())
    )

    questions = attempt.quiz.questions.prefetch_related(
        "choices"
    ).all()

    return render(
        request,
        "core/quiz_take.html",
        {
            "attempt": attempt,
            "questions": questions,
            "remaining_seconds": remaining_seconds,
        }
    )


@login_required
def quiz_result(request, pk):
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related("quiz"),
        pk=pk,
        student=request.user
    )

    if attempt.status == QuizAttempt.STATUS_IN_PROGRESS:
        return redirect("quiz_take", pk=attempt.pk)

    answers = attempt.answers.select_related(
        "question",
        "selected_choice"
    ).all()

    return render(
        request,
        "core/quiz_result.html",
        {
            "attempt": attempt,
            "answers": answers,
        }
    )
@login_required
@role_required("ADMIN")
def quiz_correction_list(request):
    answers = QuizAnswer.objects.filter(
        attempt__status=QuizAttempt.STATUS_PENDING,
        question__question_type=Question.TYPE_WRITTEN,
        awarded_points__isnull=True,
    ).select_related(
        "attempt",
        "attempt__student",
        "attempt__quiz",
        "question",
    ).order_by("attempt__submitted_at")

    return render(
        request,
        "core/quiz_correction_list.html",
        {"answers": answers},
    )


@login_required
@role_required("ADMIN")
def quiz_correct_answer(request, pk):
    answer = get_object_or_404(
        QuizAnswer.objects.select_related(
            "attempt",
            "attempt__quiz",
            "attempt__student",
            "question",
        ),
        pk=pk,
        attempt__status=QuizAttempt.STATUS_PENDING,
        question__question_type=Question.TYPE_WRITTEN,
        awarded_points__isnull=True,
    )

    form = QuizAnswerGradingForm(
        request.POST or None,
        instance=answer,
    )

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            corrected_answer = form.save(commit=False)
            corrected_answer.corrected_by = request.user
            corrected_answer.corrected_at = timezone.now()
            corrected_answer.save()

            attempt = QuizAttempt.objects.select_for_update().get(
                pk=answer.attempt_id
            )

            all_answers = QuizAnswer.objects.filter(attempt=attempt)

            total = sum(
                (
                    item.awarded_points
                    for item in all_answers
                    if item.awarded_points is not None
                ),
                Decimal("0.00"),
            )

            pending = all_answers.filter(
                awarded_points__isnull=True
            ).exists()

            attempt.score = total

            if pending:
                attempt.status = QuizAttempt.STATUS_PENDING
                attempt.graded_at = None
            else:
                attempt.status = QuizAttempt.STATUS_GRADED
                attempt.graded_at = timezone.now()

            attempt.save(
                update_fields=["score", "status", "graded_at"]
            )

            if not pending:
                Notification.objects.create(
                    recipient=attempt.student,
                    actor=request.user,
                    message=f"La correction de votre évaluation « {attempt.quiz.title} » est terminée. Votre résultat est disponible.",
                    target_url=f"/quiz/tentative/{attempt.pk}/resultat/",
                )

        messages.success(
            request,
            "La réponse a été corrigée et la note recalculée.",
        )

        return redirect("quiz_correction_list")

    return render(
        request,
        "core/quiz_correct_answer.html",
        {"answer": answer, "form": form},
    )
@login_required
@role_required("ADMIN")
@login_required
@role_required("ADMIN")
def quiz_results_dashboard(request):
    User = get_user_model()

    quizzes = Quiz.objects.select_related(
        "subject"
    ).order_by("-created_at")

    quiz_id = request.GET.get("quiz")

    if quiz_id:
        quiz = get_object_or_404(Quiz, pk=quiz_id)
    else:
        quiz = quizzes.first()

    students = User.objects.filter(
        member_profile__role="STUDENT",
        is_active=True,
    ).select_related(
        "member_profile"
    ).order_by("last_name", "first_name", "username")

    results = []
    participant_ids = set()
    percentages = []

    pending_count = 0
    in_progress_count = 0

    if quiz:
        attempts = QuizAttempt.objects.filter(
            quiz=quiz
        ).select_related(
            "student"
        ).order_by("-started_at", "-pk")

        pending_count = attempts.filter(
            status=QuizAttempt.STATUS_PENDING
        ).count()

        in_progress_count = attempts.filter(
            status=QuizAttempt.STATUS_IN_PROGRESS
        ).count()

        attempts_by_student = {}

        for attempt in attempts:
            attempts_by_student.setdefault(
                attempt.student_id, []
            ).append(attempt)

        for student in students:
            student_attempts = attempts_by_student.get(
                student.pk, []
            )

            if not student_attempts:
                results.append({
                    "student": student,
                    "latest": None,
                    "best": None,
                    "percentage": None,
                    "best_percentage": None,
                })
                continue

            participant_ids.add(student.pk)
            latest = student_attempts[0]

            graded = [
                a for a in student_attempts
                if a.status == QuizAttempt.STATUS_GRADED
            ]

            def get_percentage(attempt):
                if attempt.max_score <= 0:
                    return 0
                return float(
                    attempt.score / attempt.max_score * 100
                )

            best = max(
                graded,
                key=get_percentage,
                default=None,
            )

            percentage = None

            if latest.status == QuizAttempt.STATUS_GRADED:
                percentage = round(
                    get_percentage(latest), 2
                )
                percentages.append(percentage)

            best_percentage = (
                round(get_percentage(best), 2)
                if best else None
            )

            results.append({
                "student": student,
                "latest": latest,
                "best": best,
                "percentage": percentage,
                "best_percentage": best_percentage,
            })

    total_students = students.count()
    participants = len(participant_ids)

    average = (
        round(sum(percentages) / len(percentages), 2)
        if percentages else None
    )

    context = {
        "quizzes": quizzes,
        "selected_quiz": quiz,
        "results": results,
        "total_students": total_students,
        "participants": participants,
        "absent_count": total_students - participants,
        "pending_count": pending_count,
        "in_progress_count": in_progress_count,
        "average": average,
    }

    return render(
        request,
        "core/quiz_results_dashboard.html",
        context,
    )

# =====================================================
# NOTIFICATIONS
# =====================================================

from .models import Notification


@login_required
def notification_list(request):
    notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related("actor")

    return render(
        request,
        "core/notifications.html",
        {"notifications": notifications},
    )


@login_required
def notification_open(request, pk):
    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user,
    )

    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])

    target = notification.target_url

    if target and url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(target)

    return redirect("notification_list")


@login_required
@role_required("ADMIN")
def quiz_preview(request, pk):
    quiz = get_object_or_404(
        Quiz.objects.select_related("subject").prefetch_related(
            "questions__choices"
        ),
        pk=pk,
    )

    questions = []

    for question in quiz.questions.all():
        questions.append({
            "text": question.text,
            "question_type": question.question_type,
            "points": question.points,
            "choices": [
                choice.text
                for choice in question.choices.all()
            ],
        })

    return render(request, "core/quiz_preview.html", {
        "quiz": quiz,
        "questions": questions,
    })
