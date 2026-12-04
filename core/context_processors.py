def notification_count(request):
    if request.user.is_authenticated:
        from .models import Notification

        count = Notification.objects.filter(
            recipient=request.user,
            read_at__isnull=True,
        ).count()
    else:
        count = 0

    return {"unread_notifications_count": count}
