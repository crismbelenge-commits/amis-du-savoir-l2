from io import BytesIO
from xml.sax.saxutils import escape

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
from datetime import date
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

    total_in = contributions.aggregate(v=Sum("amount"))["v"] or Decimal("0")
    total_out = expenses.aggregate(v=Sum("amount"))["v"] or Decimal("0")

    fees = list(
        WeeklyFee.objects.filter(month=month_start).order_by("week_number")
    )
    fees_by_week = {fee.week_number: fee for fee in fees}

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
            if any(w["status"] == "Impay?" for w in row["weeks"])
        ]
    elif payment_filter == "partial":
        weekly_rows = [
            row for row in weekly_rows
            if any(w["status"] == "Partiellement pay?" for w in row["weeks"])
        ]
    elif payment_filter == "paid":
        weekly_rows = [
            row for row in weekly_rows
            if configured_weeks > 0
            and all(
                w["status"] == "Pay?"
                for w in row["weeks"]
                if w["fee"]
            )
        ]

    return render(request, "core/finance.html", {
        "contributions": contributions,
        "expenses": expenses,
        "total_in": total_in,
        "total_out": total_out,
        "balance": total_in - total_out,
        "privileged": privileged,
        "weekly_rows": weekly_rows,
        "payment_filter": payment_filter,
        "month_value": month_start.strftime("%Y-%m"),
        "month_label": month_start.strftime("%m/%Y"),
        "fees": fees,
    })


@login_required
@role_required("ADMIN")
def configure_weekly_fee(request):
    from .forms_finance import WeeklyFeeForm

    existing = None
    if request.method == "POST":
        try:
            month_raw = request.POST.get("month", "")
            week_raw = request.POST.get("week_number", "")
            if month_raw and week_raw:
                month_start = date.fromisoformat(month_raw).replace(day=1)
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
        amount = form.cleaned_data["amount"]

        fee = WeeklyFee.objects.filter(
            month=month_start,
            week_number=week_number,
        ).first()

        if fee and fee.payments.exists() and fee.amount != amount:
            form.add_error(
                "amount",
                "Le montant ne peut pas être modifié : des paiements "
                "ont déjà été enregistrés pour cette semaine.",
            )
        else:
            fee = form.save(commit=False)
            fee.month = month_start
            fee.set_by = request.user
            fee.save()
            messages.success(request, "Montant hebdomadaire configuré.")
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
