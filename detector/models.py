from django.conf import settings
from django.db import models

class DetectionSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='detection_sessions', null=True, blank=True)
    source = models.CharField(max_length=255, default='Uploaded video')
    started_at = models.DateTimeField(auto_now_add=True)
    total_objects = models.PositiveIntegerField(default=0)
    summary = models.JSONField(default=dict, blank=True)
    result_video = models.CharField(max_length=500, blank=True)
    result_image = models.CharField(max_length=500, blank=True)

    def __str__(self):
        return f'Session {self.pk} - {self.started_at:%Y-%m-%d %H:%M}'
