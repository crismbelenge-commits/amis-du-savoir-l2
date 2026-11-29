from django.contrib import admin
from .models import (MemberProfile, Subject, Course, Exercise, PracticalWork,
                     Announcement, ScheduleEvent, DiscussionTopic, DiscussionReply,
                     DirectMessage, Contribution, Expense, GalleryImage)

@admin.register(MemberProfile)
class MemberProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "matricule", "role", "phone")
    list_filter = ("role",)
    search_fields = ("user__username", "user__first_name", "user__last_name", "matricule")

admin.site.register(Subject)
admin.site.register(Course)
admin.site.register(Exercise)
admin.site.register(PracticalWork)
admin.site.register(Announcement)
admin.site.register(ScheduleEvent)
admin.site.register(DiscussionTopic)
admin.site.register(DiscussionReply)
admin.site.register(DirectMessage)
admin.site.register(Contribution)
admin.site.register(Expense)
admin.site.register(GalleryImage)
