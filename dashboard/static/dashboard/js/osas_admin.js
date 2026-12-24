(function () {
  'use strict';

  let osasPieChart, osasBarChart;
  let currentData = null;

  let currentFilters = { year: '', semester: '' };
  let latestLoad = 0;
  const skeletons = new Map();
  const BUSY_DELAY_MS = 150;
  const COUNTS_ERROR = 'Could not load the counts. Reload the page to try again.';
  const NO_FEEDBACK = 'No feedback for these filters.';
  const SENTIMENT_TONES = { positive: 'success', neutral: 'warning', negative: 'danger' };
  // The classes of unfold/helpers/label.html, so the labels look the same as in the admin lists.
  const LABEL_TONES = {
    success: 'bg-green-100 text-green-700 dark:bg-green-500/20 dark:text-green-400',
    default: 'bg-base-500/8 text-base-700 dark:bg-base-500/20 dark:text-base-200',
    danger: 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-400',
    warning: 'bg-orange-100 text-orange-700 dark:bg-orange-500/20 dark:text-orange-400',
    info: 'bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-400'
  };

  function detectDarkMode() {
    return document.documentElement.classList.contains('dark');
  }

  // Light falls from the top of each bar.
  function glassBar(color) {
    return ({ chart: { ctx, chartArea, scales }, raw }) => {
      if (!chartArea) return;
      const light = ctx.createLinearGradient(0, scales.y.getPixelForValue(raw), 0, chartArea.bottom);
      light.addColorStop(0, `${color}99`);
      light.addColorStop(1, `${color}26`);
      return light;
    };
  }

  function getChartColors() {
    const style = getComputedStyle(document.documentElement);
    const color = name => style.getPropertyValue(name).trim();

    return {
      edges: ['--positive', '--neutral', '--negative'].map(color),
      glass: ['--positive-glass', '--neutral-glass', '--negative-glass'].map(color),
      text: color('--text-color'),
      line: color('--line-color'),
      card: color('--card-color')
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

    const colors = getChartColors();
    const tooltip = {
      titleColor: colors.text,
      bodyColor: colors.text,
      backgroundColor: colors.card,
      borderColor: colors.line,
      borderWidth: 1,
      padding: 10,
      boxPadding: 4,
      usePointStyle: true
    };
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;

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
        type: 'doughnut',
        data: {
          labels: ['Positive', 'Neutral', 'Negative'],
          datasets: [{
            data: pieData,
            backgroundColor: colors.glass.map(color => `${color}59`),
            borderColor: colors.edges,
            borderWidth: 1,
            borderRadius: 4,
            spacing: pieData.filter(Boolean).length > 1 ? 4 : 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: '72%',
          plugins: {
            legend: { display: false },
            tooltip
          }
        }
      });
    }

    const barCanvas = document.getElementById('osasBarChart');
    if (barCanvas && barCanvas.getContext && window.Chart && data.services) {
      const ctx = barCanvas.getContext('2d');
      const serviceLabels = data.services.map(s => s.name);
      const seriesKeys = [...document.querySelectorAll('.series-keys button')];

      if (osasBarChart) {
        osasBarChart.destroy();
      }

      const useDataLabels = typeof ChartDataLabels !== 'undefined';
      
      osasBarChart = new Chart(ctx, {
        type: 'bar',
        plugins: useDataLabels ? [ChartDataLabels] : [],
        data: {
          labels: serviceLabels,
          datasets: seriesKeys.map((key, i) => ({
            label: key.textContent,
            data: data.services.map(s => Number(s[key.textContent.toLowerCase()] || 0)),
            hidden: key.getAttribute('aria-pressed') === 'false',
            backgroundColor: glassBar(colors.glass[i]),
            borderColor: colors.edges[i],
            borderWidth: 1,
            borderRadius: 4,
            // Keeps the three bars of a service together when there is room to spare.
            categoryPercentage: ({ chart }) => Math.min(0.75, 165 * serviceLabels.length / chart.width),
            barPercentage: 0.88,
            maxBarThickness: 48
          }))
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          layout: { padding: { top: 20 } },
          plugins: {
            datalabels: {
              // Narrow bars have no room for numbers; the service cards show them too.
              display: ({ chart, dataset, dataIndex }) =>
                dataset.data[dataIndex] > 0 && chart.width >= 140 * serviceLabels.length && 'auto',
              anchor: 'end',
              align: 'end',
              offset: 2,
              color: colors.text,
              font: { size: 11, weight: 500 },
              formatter: value => value.toLocaleString()
            },
            legend: { display: false },
            tooltip
          },
          scales: {
            y: {
              beginAtZero: true,
              max: Math.max(1, ...data.services.flatMap(s => [s.positive, s.neutral, s.negative])),
              border: { display: false },
              grid: { color: colors.line, drawTicks: false },
              ticks: { color: colors.text, includeBounds: false, maxTicksLimit: 6, padding: 8, precision: 0 }
            },
            x: {
              border: { color: colors.line },
              grid: { display: false },
              ticks: {
                autoSkip: false,
                // On a phone, two-line names fit side by side, so keep them level.
                maxRotation: ({ chart }) => chart.width < 480 && chart.width >= 65 * serviceLabels.length ? 0 : 50,
                color: colors.text,
                font: ({ chart }) => ({ size: chart.width < 480 ? 11 : 12 }),
                callback(value) {
                  const name = this.getLabelForValue(value);
                  return this.chart.width < 480 ? name.split(' ') : name;
                }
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
  document.querySelectorAll('.chart-error').forEach(message => { message.textContent = data.total ? '' : NO_FEEDBACK; });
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
  document.getElementById('service-cards').innerHTML = `<p class="text-subtle">${COUNTS_ERROR}</p>`;
  ['service-priority-list', 'dynamic-action-items'].forEach(id => {
    document.getElementById(id).innerHTML = `<li class="text-subtle">${COUNTS_ERROR}</li>`;
  });
  updateTotalDescription();
}

function showRecentError() {
  document.getElementById('recent-feedback-list').innerHTML =
    '<li class="text-subtle">Could not load recent feedback. Reload the page to try again.</li>';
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

  function label(text, tone) {
    return `<span class="inline-block font-semibold rounded-default text-[11px] uppercase whitespace-nowrap h-6 leading-6 px-2 ${LABEL_TONES[tone]}">${escapeHtml(text)}</span>`;
  }

  function renderRecentFeedback(items) {
    const list = document.getElementById('recent-feedback-list');
    if (!list) return;

    if (!items || !items.length) {
      list.innerHTML = `<li class="text-subtle">No recent feedback.</li>`;
      return;
    }

    list.innerHTML = items.map(it => `
      <li>
        <h3>${escapeHtml(it.service || 'Unknown Service')}</h3>
        ${label(it.sentiment || 'Unknown', SENTIMENT_TONES[it.sentiment?.toLowerCase()] || 'default')}
        <p>"${escapeHtml(it.comments)}"</p>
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
      target.innerHTML = createRecommendationCard({
        label: 'Info',
        tone: 'info',
        message: 'Add feedback to generate personalized recommendations for service improvements.'
      });
      return;
    }

    const recommendations = generateOSASRecommendations(services);

    if (!recommendations.length) {
      target.innerHTML = createRecommendationCard({
        label: 'Excellent',
        tone: 'success',
        message: 'All OSAS services are performing within acceptable ranges.',
        advice: 'Continue maintaining current service quality standards.'
      });
      return;
    }

    target.innerHTML = recommendations.map(createRecommendationCard).join('');
  }

  function createRecommendationCard(rec) {
    return `
      <li>
        ${label(rec.label, rec.tone)}
        <p class="text-important">${escapeHtml(rec.message)}</p>
        ${rec.advice ? `<p class="text-subtle">${escapeHtml(rec.advice)}</p>` : ''}
      </li>`;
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

    const mostNegative = byNegativeDesc.find(s => s.total >= config.urgent.minSample);
    if (mostNegative && mostNegative.pctNeg >= config.urgent.negativeThreshold) {
      recommendations.push({
        priority: 1,
        label: 'Urgent',
        tone: 'danger',
        message: `${mostNegative.name} needs immediate attention, receiving ${mostNegative.pctNeg}% negative feedback.`,
        advice: 'Address concerns as soon as possible to improve service quality.'
      });
    }

    const mostNeutral = byNeutralDesc.find(s => s.total >= config.review.minSample);
    if (mostNeutral && mostNeutral.pctNeu >= config.review.neutralThreshold && !recommendations.find(r => r.message.includes(mostNeutral.name))) {
      recommendations.push({
        priority: 2,
        label: 'Review',
        tone: 'warning',
        message: `${mostNeutral.name} has ${mostNeutral.pctNeu}% neutral feedback.`,
        advice: 'Focus on converting these average experiences into positive outcomes through targeted improvements and engagement.'
      });
    }

    const mostPositive = byPositiveDesc.find(s => s.total >= config.maintain.minSample && s.pctNeg < config.urgent.negativeThreshold);
    if (mostPositive && mostPositive.sat >= config.maintain.positiveThreshold) {
      recommendations.push({
        priority: 3,
        label: 'Maintain',
        tone: 'success',
        message: `${mostPositive.name} is showing excellent performance with ${mostPositive.sat}% Positive Sentiments.`,
        advice: 'Maintain current practices and recognize this achievement to sustain success.'
      });
    }

    const totalFeedback = services.reduce((sum, s) => sum + s.total, 0);
    if (totalFeedback < config.engagement.totalFeedbackMin) {
      recommendations.push({
        priority: 4,
        label: 'Engagement',
        tone: 'info',
        message: `Limited feedback participation detected (${totalFeedback} total responses).`,
        advice: 'Consider implementing strategies to increase student engagement and feedback collection across all services.'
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
      { id: 'osas-pie-total', value: total.toLocaleString() },
      { id: 'osas-pie-positive-percent', value: `${posPercent}%` },
      { id: 'osas-pie-neutral-percent', value: `${neuPercent}%` },
      { id: 'osas-pie-negative-percent', value: `${negPercent}%` }
    ];

    percentElements.forEach(item => {
      const element = document.getElementById(item.id);
      if (element) element.textContent = item.value;
    });


    const priorityContainer = el('service-priority-list');
    if (priorityContainer) {
      const sorted = [...(data.services || [])]
        .sort((a, b) => (Number(b.percent_negative || 0)) - (Number(a.percent_negative || 0)));

      priorityContainer.innerHTML = sorted.map(svc => {
        const pctNeg = Number(svc.percent_negative || 0);
        const [priority, tone] = pctNeg >= 20 ? ['Urgent', 'danger']
          : pctNeg >= 10 ? ['Medium', 'warning']
            : pctNeg >= 5 ? ['Low', 'info']
              : ['Excellent', 'success'];

        return `
          <li data-tone="${tone}">
            <h3>${escapeHtml(svc.name)}</h3>
            <span class="text-subtle text-xs">${pctNeg}% negative</span>
            ${label(priority, tone)}
            <div class="meter"><i style="width:${pctNeg}%"></i></div>
          </li>`;
      }).join('') || `<li class="text-subtle">${NO_FEEDBACK}</li>`;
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
      field('satisfaction').textContent = `${svc.satisfaction}%`;
      const segments = card.querySelectorAll('.share-bar > i');
      ['positive', 'neutral', 'negative'].forEach((name, i) => {
        field(name).textContent = svc[name].toLocaleString();
        segments[i].style.flexGrow = svc[name];
      });
      return card;
    });
    const container = document.getElementById('service-cards');
    container.replaceChildren(...cards);
    if (!cards.length) container.innerHTML = `<p class="text-subtle">${NO_FEEDBACK}</p>`;
  }

  function watchWordcloud() {
    const container = document.querySelector('.wordcloud-container[aria-busy]');
    if (!container) return;
    const image = container.querySelector('img');
    const loaded = () => container.removeAttribute('aria-busy');
    const failed = () => {
      container.innerHTML = '<p class="text-subtle">The WordCloud could not load. Reload the page to try again.</p>';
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

  function toggleSeries(event) {
    const key = event.target.closest('button');
    if (!key) return;
    const show = key.getAttribute('aria-pressed') === 'false';
    key.setAttribute('aria-pressed', show);
    osasBarChart?.setDatasetVisibility([...event.currentTarget.children].indexOf(key), show);
    osasBarChart?.update();
  }

  function initializeEventHandlers() {
    const dialog = document.getElementById('filter-drawer');
    const form = document.getElementById('filter-form');

    document.querySelector('.series-keys').addEventListener('click', toggleSeries);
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