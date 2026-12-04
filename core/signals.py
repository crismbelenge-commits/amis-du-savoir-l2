from django.contrib.auth.models import User
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.urls import reverse

from .models import (
    MemberProfile,
    Notification,
    Quiz,
    DirectMessage,
    DiscussionReply,
)


@receiver(post_save, sender=User)
def create_member_profile(sender, instance, created, **kwargs):
    if created:
        MemberProfile.objects.get_or_create(user=instance)


@receiver(pre_save, sender=Quiz)
def remember_quiz_publication_state(sender, instance, **kwargs):
    if instance.pk:
        instance._was_published = (
            Quiz.objects.filter(pk=instance.pk)
            .values_list("published", flat=True)
            .first()
        )
    else:
        instance._was_published = False


@receiver(post_save, sender=Quiz)
def notify_new_published_quiz(sender, instance, created, **kwargs):
    was_published = getattr(instance, "_was_published", False)

    if not instance.published or (not created and was_published):
        return

    recipients = User.objects.filter(is_active=True)
    if instance.created_by_id:
        recipients = recipients.exclude(pk=instance.created_by_id)

    title = instance.title or "Nouvelle ?valuation"
    url = reverse("quiz_list")

    Notification.objects.bulk_create([
        Notification(
            recipient=user,
            actor=instance.created_by,
            message=f"Nouvelle ?valuation disponible : {title}",
            target_url=url,
        )
        for user in recipients
    ])


@receiver(post_save, sender=DirectMessage)
def notify_new_direct_message(sender, instance, created, **kwargs):
    if not created:
        return

    Notification.objects.create(
        recipient=instance.recipient,
        actor=instance.sender,
        message=f"Nouveau message de {instance.sender.username}",
        target_url=reverse(
            "conversation",
            kwargs={"username": instance.sender.username},
        ),
    )


@receiver(post_save, sender=DiscussionReply)
def notify_new_discussion_reply(sender, instance, created, **kwargs):
    if not created:
        return

    recipient = instance.topic.author

    if recipient.pk == instance.author_id:
        return

    Notification.objects.create(
        recipient=recipient,
        actor=instance.author,
        message=f"Nouvelle réponse dans la discussion : {instance.topic.title}",
        target_url=reverse(
            "topic_detail",
            kwargs={"pk": instance.topic_id},
        ),
    )
