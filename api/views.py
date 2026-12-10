from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from warehouse.models import FactFeedback

SEMESTER_MONTHS = {"1": (8, 12), "2": (1, 5)}
SENTIMENT_COUNTS = {
    label.lower(): Count("pk", filter=Q(sentiment__label=label))
    for label in ("Positive", "Neutral", "Negative")
}


def _pct(n, d):
    return round(n / d * 100) if d else 0


def _in_semester(qs, semester):
    start, end = SEMESTER_MONTHS[semester]
    return qs.filter(timestamp__month__gte=start, timestamp__month__lte=end)


@staff_member_required
@require_GET
def osas_sentiment_dashboard(request):
    totals = FactFeedback.objects.aggregate(total=Count("pk"), **SENTIMENT_COUNTS)
    per_service = (
        FactFeedback.objects.values("service__service_name")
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
    """
    Most recent OSAS feedback.
    Supports: ?limit=5&year=2024&semester=1&all_time=true
    """
    limit = int(request.GET.get('limit', 5))
    year = request.GET.get("year")
    semester = request.GET.get("semester")

    qs = FactFeedback.objects.select_related('service', 'sentiment')
    if request.GET.get("all_time", "false").lower() != "true" and year and year != 'all':
        try:
            qs = qs.filter(timestamp__year=int(year))
        except ValueError:
            pass
    if semester in SEMESTER_MONTHS:
        qs = _in_semester(qs, semester)

    return JsonResponse([
        {
            "service": (f.service and f.service.service_name) or "Unknown",
            "sentiment": (f.sentiment and f.sentiment.label) or "Unknown",
            "comments": f.comments or "",
        }
        for f in qs.order_by('-timestamp')[:max(1, min(limit, 20))]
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

    if semester in SEMESTER_MONTHS:
        feedbacks = _in_semester(feedbacks, semester)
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
