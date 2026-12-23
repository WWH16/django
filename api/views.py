from django import forms
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils.text import Truncator
from django.views.decorators.http import require_GET

from system.models import SEMESTER_TERMS, Semester, in_semester
from warehouse.models import FactFeedback

SENTIMENT_COUNTS = {
    label.lower(): Count("pk", filter=Q(sentiment__label=label))
    for label in ("Positive", "Neutral", "Negative")
}


def _pct(n, d):
    return round(n / d * 100) if d else 0


class FilterForm(forms.Form):
    year = forms.IntegerField(required=False)
    semester = forms.TypedChoiceField(choices=Semester.Term.choices, coerce=int, empty_value=None, required=False)
    limit = forms.IntegerField(min_value=1, max_value=20, required=False)

    def facts(self):
        facts = FactFeedback.objects.all()
        if self.cleaned_data["year"]:
            facts = facts.filter(timestamp__year=self.cleaned_data["year"])
        if self.cleaned_data["semester"]:
            facts = in_semester(facts, self.cleaned_data["semester"])
        return facts


@staff_member_required
@require_GET
def osas_sentiment_dashboard(request):
    form = FilterForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    facts = form.facts()
    totals = facts.aggregate(total=Count("pk"), **SENTIMENT_COUNTS)
    per_service = (
        facts.values("service__service_name")
        .annotate(**SENTIMENT_COUNTS)
        .order_by("service__service_name")
    )

    services = []
    for row in per_service:
        p, u, n = row["positive"], row["neutral"], row["negative"]
        services.append({
            "name": row["service__service_name"] or "Unknown",
            "positive": p,
            "neutral": u,
            "negative": n,
            "satisfaction": _pct(p, p + u + n),
            "percent_negative": _pct(n, p + u + n),
        })

    return JsonResponse({
        **totals,
        "positive_percent": _pct(totals["positive"], totals["total"]),
        "neutral_percent":  _pct(totals["neutral"], totals["total"]),
        "negative_percent": _pct(totals["negative"], totals["total"]),
        "services": services,
    })


@staff_member_required
@require_GET
def recent_osas_feedback(request):
    form = FilterForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    facts = form.facts().select_related("service", "sentiment").order_by("-timestamp")
    return JsonResponse([
        {
            "service": (f.service and f.service.service_name) or "Unknown",
            "sentiment": (f.sentiment and f.sentiment.label) or "Unknown",
            "comments": Truncator(f.comments or "").chars(90),
        }
        for f in facts[:form.cleaned_data["limit"] or 5]
    ], safe=False)


@staff_member_required
@require_GET
def service_feedback_by_semester(request):
    year = request.GET.get("year")
    all_time = request.GET.get("all_time", "false").lower() == "true"
    semester = request.GET.get("semester")

    feedbacks = FactFeedback.objects.all()

    if not all_time:
        if not year:
            return JsonResponse({"error": "Missing required parameter: year"}, status=400)
        try:
            year = int(year)
        except ValueError:
            return JsonResponse({"error": "Invalid year format"}, status=400)
        feedbacks = feedbacks.filter(timestamp__year=year)

    if semester in SEMESTER_TERMS:
        feedbacks = in_semester(feedbacks, semester)
    elif semester is not None:
        return JsonResponse({"error": "Invalid semester. Use ?semester=1|2."}, status=400)

    grouped = (
        feedbacks.values("service__service_name")
        .annotate(total=Count("pk"), **SENTIMENT_COUNTS)
        .order_by("service__service_name")
    )

    results = [
        {
            "service": r["service__service_name"] or "Unknown Service",
            "positive": r["positive"],
            "neutral": r["neutral"],
            "negative": r["negative"],
            "total": r["total"],
            "positive_percent": _pct(r["positive"], r["total"]),
            "neutral_percent": _pct(r["neutral"], r["total"]),
            "negative_percent": _pct(r["negative"], r["total"]),
        }
        for r in grouped
    ]

    return JsonResponse({
        "year": year if not all_time else "all",
        "semester": semester,
        "services": results
    })
