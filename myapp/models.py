from django.db import models

# Create your models here.
class EmployeeMetrics(models.Model):
    call_id = models.CharField(max_length=50)
    customer_name = models.CharField(max_length=100, blank=True, null=True)
    customer_email = models.EmailField(blank=True, null=True)
    sentiment = models.CharField(max_length=20)
    quality_score = models.FloatField()
    needs_review = models.BooleanField(default=False)
    review_reason = models.TextField(blank=True)
    supervisor_summary = models.TextField(blank=True)
    customer_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.call_id} - {self.customer_name or 'Customer'}"