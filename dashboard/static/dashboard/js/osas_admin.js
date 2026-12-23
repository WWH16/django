(function () {
  'use strict';

  let osasPieChart, osasBarChart;
  let currentData = null;

  let currentFilters = { year: '', semester: '' };
  let latestLoad = 0;
  const skeletons = new Map();
  const BUSY_DELAY_MS = 150;
  const COUNTS_ERROR = 'Could not load the counts. Reload the page to try again.';

  function detectDarkMode() {
    return document.documentElement.classList.contains('dark');
  }

  function getChartColors() {
    const isDark = detectDarkMode();

    return {
      textColor: isDark ? '#e5e7eb' : '#374151',
      axisColor: isDark ? '#d1d5db' : '#374151',
      legendColor: isDark ? '#f3f4f6' : '#374151',
      gridColor: isDark ? 'rgba(209, 213, 219, 0.2)' : 'rgba(55, 65, 81, 0.2)',
      tooltipBackground: isDark ? '#1f2937' : '#ffffff',
      tooltipTextColor: isDark ? '#f9fafb' : '#0f172a',
      tooltipBorderColor: isDark ? 'rgba(209, 213, 219, 0.3)' : 'rgba(55, 65, 81, 0.2)',

      positive: {
        background: 'rgba(75, 192, 192, 0.75)',
        border: 'rgba(75, 192, 192, 1)',
        backgroundLight: 'rgba(75, 192, 192, 0.28)'
      },
      neutral: {
        background: 'rgba(255, 205, 86, 0.75)',
        border: 'rgba(255, 205, 86, 1)',
        backgroundLight: 'rgba(255, 205, 86, 0.28)'
      },
      negative: {
        background: 'rgba(255, 99, 132, 0.75)',
        border: 'rgba(255, 99, 132, 1)',
        backgroundLight: 'rgba(255, 99, 132, 0.28)'
      }
    };
  }

  function updateTotalDescription() {
    const totalDescEl = document.getElementById('osas-total-description');
    if (!totalDescEl) return;

    const semesterText = { '1': '1st', '2': '2nd' }[currentFilters.semester];
    let description = 'All Time';
    if (currentFilters.year && semesterText) {
      description = `${currentFilters.year}, ${semesterText} Semester`;
    } else if (currentFilters.year) {
      description = currentFilters.year;
    } else if (semesterText) {
      description = `${semesterText} Semester`;
    }

    totalDescEl.textContent = description;
  }

function renderCharts(data) {
  try {
    if (!data) return;
    currentData = data;

    const CHART_COLORS = getChartColors();

    let total = 0, pos = 0, neu = 0, neg = 0;
    if (data.services && Array.isArray(data.services)) {
      data.services.forEach(service => {
        const p = Number(service.positive || 0);
        const n = Number(service.neutral || 0);
        const ng = Number(service.negative || 0);
        pos += p;
        neu += n;
        neg += ng;
        total += (p + n + ng);
      });
    }

    const pieCanvas = document.getElementById('osasPieChart');
    if (pieCanvas && pieCanvas.getContext && window.Chart) {
      const pieCtx = pieCanvas.getContext('2d');
      const pieData = [pos, neu, neg];

      if (osasPieChart) {
        osasPieChart.destroy();
      }

      osasPieChart = new Chart(pieCtx, {
        type: 'pie',
        data: {
          labels: ['Positive', 'Neutral', 'Negative'],
          datasets: [{
            backgroundColor: [
              CHART_COLORS.positive.background,
              CHART_COLORS.neutral.background,
              CHART_COLORS.negative.background
            ],
            borderColor: [
              CHART_COLORS.positive.border,
              CHART_COLORS.neutral.border,
              CHART_COLORS.negative.border
            ],
            data: pieData,
            borderWidth: 1,
            hoverOffset: 5
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          color: CHART_COLORS.textColor,
          plugins: {
            datalabels: {
              display: false
            },
            legend: {
              position: 'bottom',
              labels: {
                color: CHART_COLORS.legendColor,
                font: { weight: '600', size: 12 },
                usePointStyle: true,
                pointStyle: 'circle',
                boxWidth: 12,
                padding: 20
              }
            },
            tooltip: {
              titleColor: CHART_COLORS.tooltipTextColor,
              bodyColor: CHART_COLORS.tooltipTextColor,
              backgroundColor: CHART_COLORS.tooltipBackground,
              borderColor: CHART_COLORS.tooltipBorderColor,
              borderWidth: 1,
              padding: 8
            }
          }
        }
      });
    }

    const barCanvas = document.getElementById('osasBarChart');
    if (barCanvas && barCanvas.getContext && window.Chart && data.services) {
      const ctx = barCanvas.getContext('2d');
      const serviceLabels = data.services.map(s => s.name);
      const positiveData = data.services.map(s => Number(s.positive || 0));
      const neutralData = data.services.map(s => Number(s.neutral || 0));
      const negativeData = data.services.map(s => Number(s.negative || 0));

      if (osasBarChart) {
        osasBarChart.destroy();
      }

      const useDataLabels = typeof ChartDataLabels !== 'undefined';
      
      osasBarChart = new Chart(ctx, {
        type: 'bar',
        plugins: useDataLabels ? [ChartDataLabels] : [],
        data: {
          labels: serviceLabels,
          datasets: [
            {
              label: 'Positive',
              data: positiveData,
              backgroundColor: CHART_COLORS.positive.backgroundLight,
              borderColor: CHART_COLORS.positive.border,
              borderWidth: 1,
              maxBarThickness: 48
            },
            {
              label: 'Neutral',
              data: neutralData,
              backgroundColor: CHART_COLORS.neutral.backgroundLight,
              borderColor: CHART_COLORS.neutral.border,
              borderWidth: 1,
              maxBarThickness: 48
            },
            {
              label: 'Negative',
              data: negativeData,
              backgroundColor: CHART_COLORS.negative.backgroundLight,
              borderColor: CHART_COLORS.negative.border,
              borderWidth: 1,
              maxBarThickness: 48
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          color: CHART_COLORS.textColor,
          plugins: {
            datalabels: useDataLabels ? {
              display: true,
              color: CHART_COLORS.textColor,
              
              anchor: 'start',
              align: 'start',
              offset: -15,
              font: {
                size: 11
              },
              formatter: function(value) {
                return value > 0 ? value : '';
              }
            } : { display: false },
            legend: {
              position: 'top',
              labels: {
                color: CHART_COLORS.legendColor,
                font: { weight: '600', size: 12 },
                usePointStyle: false,
                padding: 20
              }
            },
            tooltip: {
              titleColor: CHART_COLORS.tooltipTextColor,
              bodyColor: CHART_COLORS.tooltipTextColor,
              backgroundColor: CHART_COLORS.tooltipBackground,
              borderColor: CHART_COLORS.tooltipBorderColor,
              borderWidth: 1,
              padding: 8
            }
          },
          scales: {
            y: {
              beginAtZero: true,
              ticks: {
                color: CHART_COLORS.axisColor,
                font: { weight: '600', size: 11 },
                precision: 0
              },
              grid: {
                color: CHART_COLORS.gridColor,
                drawBorder: false
              }
            },
            x: {
              ticks: {
                color: CHART_COLORS.axisColor,
                font: { weight: '600', size: 11 }
              },
              grid: {
                display: false
              }
            }
          }
        }
      });
    }

  } catch (err) {
    console.error('Chart rendering error:', err);
  }
}

function filterParams() {
  return new URLSearchParams(Object.entries(currentFilters).filter(([, value]) => value));
}

function setBusy(source, busy) {
  document.querySelectorAll(`[data-loads="${source}"]`).forEach(region => {
    if (!busy) {
      region.removeAttribute('aria-busy');
    } else if (!region.hasAttribute('aria-busy')) {
      region.setAttribute('aria-busy', 'true');
      if (skeletons.has(region)) region.innerHTML = skeletons.get(region);
    }
  });
}

async function load(source, url, render, showError, loadId) {
  const busyTimer = setTimeout(() => {
    if (loadId === latestLoad) setBusy(source, true);
  }, BUSY_DELAY_MS);
  try {
    const response = await fetch(url, { headers: { 'Accept': 'application/json' } });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (loadId === latestLoad) render(data);
  } catch (error) {
    console.error(`Failed to load OSAS ${source} data:`, error);
    if (loadId === latestLoad) showError();
  } finally {
    clearTimeout(busyTimer);
    if (loadId === latestLoad) setBusy(source, false);
  }
}

function renderDashboard(data) {
  document.querySelectorAll('.chart-error').forEach(message => { message.textContent = ''; });
  renderBaseline(data);
  renderCharts(data);
  updateTotalDescription();
}

function showDashboardError() {
  currentData = null;
  [osasBarChart, osasPieChart].forEach(chart => chart?.destroy());
  osasBarChart = osasPieChart = null;
  document.querySelectorAll('.chart-error').forEach(message => { message.textContent = COUNTS_ERROR; });
  ['positive', 'neutral', 'negative', 'total'].forEach(name => {
    document.getElementById(`osas-${name}-count`).textContent = '\u2014';
  });
  ['positive', 'neutral', 'negative'].forEach(name => {
    document.getElementById(`osas-${name}-percent`).textContent = 'Could not load';
    document.getElementById(`osas-pie-${name}-percent`).textContent = '\u2014';
  });
  document.getElementById('service-cards').innerHTML = `<p class="col text-muted">${COUNTS_ERROR}</p>`;
  ['service-priority-list', 'dynamic-action-items'].forEach(id => {
    document.getElementById(id).innerHTML = `<p class="text-muted">${COUNTS_ERROR}</p>`;
  });
  updateTotalDescription();
}

function showRecentError() {
  document.getElementById('recent-feedback-list').innerHTML =
    '<li class="list-group-item text-muted">Could not load recent feedback. Reload the page to try again.</li>';
}

function applyCurrentFilters() {
  const form = new FormData(document.getElementById('filter-form'));
  currentFilters = { year: form.get('year'), semester: form.get('semester') };
  const params = filterParams();
  const loadId = ++latestLoad;

  load('dashboard', `/api/osas-sentiment-dashboard/?${params}`, renderDashboard, showDashboardError, loadId);

  params.set('limit', '5');
  load('recent', `/api/recent-osas-feedback/?${params}`, renderRecentFeedback, showRecentError, loadId);
}

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  }

  function sentimentClass(label) {
    const l = (label || '').toLowerCase();
    if (l === 'positive') return 'text-success';
    if (l === 'neutral') return 'text-warning';
    if (l === 'negative') return 'text-danger';
    return 'text-muted';
  }

  function renderRecentFeedback(items) {
    const list = document.getElementById('recent-feedback-list');
    if (!list) return;

    if (!items || !items.length) {
      list.innerHTML = `<li class="list-group-item text-muted">No recent feedback.</li>`;
      return;
    }

    list.innerHTML = items.map(it => `
      <li class="list-group-item">
        <div class="row align-items-center">
          <div class="col me-2">
            <h6 class="mb-0"><strong>${escapeHtml(it.service || 'Unknown Service')}</strong></h6>
            <span class="text-xs ${sentimentClass(it.sentiment)}">${escapeHtml(it.sentiment || 'Unknown')} Sentiment</span>
            <p class="text-xs text-muted mb-0">"${escapeHtml(it.comments)}"</p>
          </div>
        </div>
      </li>`).join('');
  }

  function renderActionItems(data) {
    const target = document.getElementById('dynamic-action-items');

    const services = (data?.services || []).map(s => {
      const p = Number(s.positive || 0);
      const u = Number(s.neutral || 0);
      const n = Number(s.negative || 0);
      const t = p + u + n;
      return {
        name: s.name,
        pos: p,
        neu: u,
        neg: n,
        total: t,
        pctNeg: t > 0 ? Math.round((n / t) * 100) : 0,
        pctNeu: t > 0 ? Math.round((u / t) * 100) : 0,
        pctPos: t > 0 ? Math.round((p / t) * 100) : 0,
        sat: t > 0 ? Math.round((p / t) * 100) : 0
      };
    }).filter(s => s.total > 0);

    if (!services.length) {
      target.innerHTML = createRecommendationCard('info', 'Info',
        'Add feedback to generate personalized recommendations for service improvements.',
        '#6c757d');
      return;
    }

    const recommendations = generateOSASRecommendations(services);

    if (!recommendations.length) {
      target.innerHTML = createRecommendationCard('excellent', 'Excellent',
        'All OSAS services are performing within acceptable ranges. Continue maintaining current service quality standards.',
        '#4bc0c0');
      return;
    }

    target.innerHTML = recommendations.map((rec, index) => {
      const isLast = index === recommendations.length - 1;
      const marginClass = isLast ? '' : ' mb-3';
      return createRecommendationCard(rec.type, rec.label, rec.message, rec.color, marginClass);
    }).join('');
  }

  function createRecommendationCard(type, label, message, color, extraClass = '') {
    return `
      <div class="p-3 rounded-default border-start${extraClass}" 
           style="border-left: 8px solid ${color}; background: color-mix(in srgb, ${color} 8%, transparent);">
        <strong style="color: ${color};">${label}:</strong>
        ${escapeHtml(message)}
      </div>
    `;
  }

  function generateOSASRecommendations(services) {
    const recommendations = [];
    const config = {
      urgent: { negativeThreshold: 15, minSample: 3 },
      review: { neutralThreshold: 20, minSample: 5 },
      maintain: { positiveThreshold: 50, minSample: 3 },
      engagement: { totalFeedbackMin: 30 }
    };

    const byNegativeDesc = [...services].sort((a, b) => b.pctNeg - a.pctNeg);
    const byNeutralDesc = [...services].sort((a, b) => b.pctNeu - a.pctNeu);
    const byPositiveDesc = [...services].sort((a, b) => b.sat - a.sat);

    const mostNegative = byNegativeDesc[0];
    if (mostNegative && mostNegative.pctNeg >= config.urgent.negativeThreshold && mostNegative.total >= config.urgent.minSample) {
      recommendations.push({
        type: 'urgent',
        priority: 1,
        label: 'Urgent',
        message: `${mostNegative.name} needs immediate attention, receiving ${mostNegative.pctNeg}% negative feedback. Address concerns as soon as possible to improve service quality.`,
        color: '#ff6384'
      });
    }

    const mostNeutral = byNeutralDesc[0];
    if (mostNeutral && mostNeutral.pctNeu >= config.review.neutralThreshold && mostNeutral.total >= config.review.minSample && !recommendations.find(r => r.message.includes(mostNeutral.name))) {
      recommendations.push({
        type: 'review',
        priority: 2,
        label: 'Review',
        message: `${mostNeutral.name} has ${mostNeutral.pctNeu}% neutral feedback. Focus on converting these average experiences into positive outcomes through targeted improvements and engagement.`,
        color: '#ffcd56'
      });
    }

    const mostPositive = byPositiveDesc[0];
    if (mostPositive && mostPositive.total >= config.maintain.minSample) {
      recommendations.push({
        type: 'maintain',
        priority: 3,
        label: 'Maintain',
        message: `${mostPositive.name} is showing excellent performance with ${mostPositive.sat}% Positive Sentiments. Maintain current practices and recognize this achievement to sustain success.`,
        color: '#4bc0c0'
      });
    }

    const totalFeedback = services.reduce((sum, s) => sum + s.total, 0);
    if (totalFeedback < config.engagement.totalFeedbackMin) {
      recommendations.push({
        type: 'engagement',
        priority: 4,
        label: 'Engagement',
        message: `Limited feedback participation detected (${totalFeedback} total responses). Consider implementing strategies to increase student engagement and feedback collection across all services.`,
        color: '#8b5cf6'
      });
    }

    return recommendations.sort((a, b) => a.priority - b.priority);
  }

  function renderBaseline(data) {
    if (!data) return;

    const total = Number(data.total || 0);
    const pos = Number(data.positive || 0);
    const neu = Number(data.neutral || 0);
    const neg = Number(data.negative || 0);

    const el = id => document.getElementById(id);

    const pc = el('osas-positive-count'); if (pc) pc.textContent = pos.toLocaleString();
    const nc = el('osas-neutral-count'); if (nc) nc.textContent = neu.toLocaleString();
    const dc = el('osas-negative-count'); if (dc) dc.textContent = neg.toLocaleString();
    const tc = el('osas-total-count'); if (tc) tc.textContent = total.toLocaleString();

    const posPercent = data.positive_percent;
    const neuPercent = data.neutral_percent;
    const negPercent = data.negative_percent;

    const percentElements = [
      { id: 'osas-positive-percent', value: `${posPercent}% of the feedbacks` },
      { id: 'osas-neutral-percent', value: `${neuPercent}% of the feedbacks` },
      { id: 'osas-negative-percent', value: `${negPercent}% of the feedbacks` },
      { id: 'osas-pie-positive-percent', value: posPercent },
      { id: 'osas-pie-neutral-percent', value: neuPercent },
      { id: 'osas-pie-negative-percent', value: negPercent }
    ];

    percentElements.forEach(item => {
      const element = document.getElementById(item.id);
      if (element) element.textContent = item.value;
    });


    const priorityContainer = el('service-priority-list');
    if (priorityContainer) {
      const sorted = [...(data.services || [])]
        .sort((a, b) => (Number(b.percent_negative || 0)) - (Number(a.percent_negative || 0)));

      priorityContainer.innerHTML = '';
      sorted.forEach(svc => {
        const pctNeg = Number(svc.percent_negative || 0);
        const barClass = pctNeg >= 20 ? 'bg-danger'
          : pctNeg >= 10 ? 'bg-warning'
            : pctNeg >= 5 ? 'bg-primary'
              : 'bg-success';
        const priority = pctNeg >= 20 ? 'Urgent'
          : pctNeg >= 10 ? 'Medium'
            : pctNeg >= 5 ? 'Low'
              : 'Excellent';

        priorityContainer.insertAdjacentHTML('beforeend', `
          <h4 class="small fw-bold">${escapeHtml(svc.name)}<span class="float-end">${priority}</span></h4>
          <div class="progress mb-4"><div class="progress-bar ${barClass}" style="width:${pctNeg}%"></div></div>
        `);
      });
    }

    renderServiceCards(data.services || []);

    renderActionItems(data);
  }

  function renderServiceCards(services) {
    const template = document.getElementById('service-card');
    const cards = services.map(svc => {
      const card = template.content.cloneNode(true);
      const field = name => card.querySelector(`[data-field="${name}"]`);
      field('name').textContent = svc.name;
      field('positive').textContent = svc.positive.toLocaleString();
      field('neutral').textContent = svc.neutral.toLocaleString();
      field('negative').textContent = svc.negative.toLocaleString();
      field('satisfaction').textContent = `${svc.satisfaction}% Positive Sentiments`;
      return card;
    });
    const container = document.getElementById('service-cards');
    container.replaceChildren(...cards);
    if (!cards.length) container.innerHTML = '<p class="col text-muted">No feedback for these filters.</p>';
  }

  function watchWordcloud() {
    const container = document.querySelector('.wordcloud-container[aria-busy]');
    if (!container) return;
    const image = container.querySelector('img');
    const loaded = () => container.removeAttribute('aria-busy');
    const failed = () => {
      container.innerHTML = '<p class="text-muted">The WordCloud could not load. Reload the page to try again.</p>';
      loaded();
    };
    if (image.complete) {
      (image.naturalWidth ? loaded : failed)();
    } else {
      image.addEventListener('load', loaded);
      image.addEventListener('error', failed);
    }
  }

  function observeThemeChanges() {
    let previousTheme = detectDarkMode();

    new MutationObserver(() => {
      const currentTheme = detectDarkMode();
      if (currentTheme === previousTheme) return;
      previousTheme = currentTheme;
      setTimeout(() => renderCharts(currentData), 100);
    }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  }

  function initializeEventHandlers() {
    const dialog = document.getElementById('filter-drawer');
    const form = document.getElementById('filter-form');

    document.getElementById('filter-btn').addEventListener('click', () => {
      dialog.returnValue = '';
      dialog.showModal();
    });
    dialog.addEventListener('click', e => {
      if (e.target === dialog) dialog.close();
    });
    dialog.addEventListener('close', () => {
      if (dialog.returnValue === 'reset') form.reset();
      if (dialog.returnValue) applyCurrentFilters();
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-skeleton]').forEach(region => skeletons.set(region, region.innerHTML));
    watchWordcloud();
    observeThemeChanges();
    initializeEventHandlers();
    applyCurrentFilters();
  });

})();