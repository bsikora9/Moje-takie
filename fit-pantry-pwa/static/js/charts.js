window.FitCharts = (() => {
  let weightChart = null;
  let exerciseChart = null;

  function shortDate(iso) {
    if (!iso || iso.length < 10) return iso;
    return `${iso.slice(8, 10)}.${iso.slice(5, 7)}`;
  }

  function themeColors() {
    const dark = document.documentElement.dataset.theme === "dark";
    return {
      tick: dark ? "#9aa9bc" : "#64748b",
      grid: dark ? "rgba(255,255,255,0.06)" : "rgba(15,23,42,0.06)",
      dot: dark ? "rgba(148,163,184,0.75)" : "rgba(100,116,139,0.55)",
      accent: dark ? "#22c55e" : "#16a34a",
      sky: dark ? "#38bdf8" : "#0ea5e9",
      skyFill: dark ? "rgba(56,189,248,0.16)" : "rgba(14,165,233,0.14)",
    };
  }

  function renderWeightChart(canvasId, points) {
    const el = document.getElementById(canvasId);
    if (!el || typeof Chart === "undefined") return;
    if (weightChart) {
      weightChart.destroy();
      weightChart = null;
    }
    if (!points || !points.length) return;

    const c = themeColors();
    const labels = points.map((p) => shortDate(p.log_date));
    const daily = points.map((p) => p.weight_kg);
    const ma7 = points.map((p) => p.ma7);

    weightChart = new Chart(el.getContext("2d"), {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Pomiar dzienny (kg)",
            data: daily,
            showLine: false,
            pointRadius: 4,
            pointHoverRadius: 6,
            pointBackgroundColor: c.dot,
            pointBorderColor: c.dot,
          },
          {
            label: "Średnia 7-dniowa",
            data: ma7,
            borderColor: c.accent,
            backgroundColor: "rgba(22, 163, 74, 0.12)",
            borderWidth: 3,
            pointRadius: 2.5,
            tension: 0.3,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: c.tick, boxWidth: 12, font: { size: 11, weight: "600" } },
          },
        },
        scales: {
          x: {
            ticks: { color: c.tick, maxTicksLimit: 7, font: { size: 11 } },
            grid: { color: c.grid },
          },
          y: {
            ticks: { color: c.tick, font: { size: 11 } },
            grid: { color: c.grid },
          },
        },
      },
    });
  }

  function renderExerciseChart(canvasId, points, metric = "est_1rm") {
    const el = document.getElementById(canvasId);
    if (!el || typeof Chart === "undefined") return;
    if (exerciseChart) {
      exerciseChart.destroy();
      exerciseChart = null;
    }
    if (!points || !points.length) return;

    const c = themeColors();
    const labels = points.map((p) => shortDate(p.workout_date));
    const values = points.map((p) => (metric === "volume" ? p.volume : p.est_1rm));
    const label = metric === "volume" ? "Objętość sesji (kg)" : "Szacowane 1RM (kg)";

    exerciseChart = new Chart(el.getContext("2d"), {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label,
            data: values,
            borderColor: c.sky,
            backgroundColor: c.skyFill,
            borderWidth: 2.8,
            pointRadius: 4,
            pointBackgroundColor: c.sky,
            tension: 0.25,
            fill: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            labels: { color: c.tick, boxWidth: 12, font: { size: 11, weight: "600" } },
          },
        },
        scales: {
          x: {
            ticks: { color: c.tick, maxTicksLimit: 7, font: { size: 11 } },
            grid: { color: c.grid },
          },
          y: {
            ticks: { color: c.tick, font: { size: 11 } },
            grid: { color: c.grid },
          },
        },
      },
    });
  }

  return { renderWeightChart, renderExerciseChart };
})();
