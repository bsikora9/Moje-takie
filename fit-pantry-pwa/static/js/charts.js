window.FitCharts = (() => {
  let weightChart = null;
  let exerciseChart = null;

  function shortDate(iso) {
    if (!iso || iso.length < 10) return iso;
    return `${iso.slice(8, 10)}.${iso.slice(5, 7)}`;
  }

  function renderWeightChart(canvasId, points) {
    const el = document.getElementById(canvasId);
    if (!el || typeof Chart === "undefined") return;
    if (weightChart) {
      weightChart.destroy();
      weightChart = null;
    }
    if (!points || !points.length) return;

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
            pointRadius: 3.5,
            pointHoverRadius: 5,
            pointBackgroundColor: "rgba(148, 163, 184, 0.72)",
            pointBorderColor: "rgba(148, 163, 184, 0.9)",
          },
          {
            label: "Średnia 7-dniowa",
            data: ma7,
            borderColor: "#10b981",
            backgroundColor: "rgba(16, 185, 129, 0.14)",
            borderWidth: 2.8,
            pointRadius: 2,
            tension: 0.28,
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
            labels: { color: "#9aa3b2", boxWidth: 12, font: { size: 11 } },
          },
        },
        scales: {
          x: {
            ticks: { color: "#697282", maxTicksLimit: 7, font: { size: 11 } },
            grid: { color: "rgba(255,255,255,0.04)" },
          },
          y: {
            ticks: { color: "#9aa3b2", font: { size: 11 } },
            grid: { color: "rgba(255,255,255,0.06)" },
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
            borderColor: "#38bdf8",
            backgroundColor: "rgba(56, 189, 248, 0.16)",
            borderWidth: 2.5,
            pointRadius: 4,
            pointBackgroundColor: "#38bdf8",
            tension: 0.22,
            fill: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            labels: { color: "#9aa3b2", boxWidth: 12, font: { size: 11 } },
          },
        },
        scales: {
          x: {
            ticks: { color: "#697282", maxTicksLimit: 7, font: { size: 11 } },
            grid: { color: "rgba(255,255,255,0.04)" },
          },
          y: {
            ticks: { color: "#9aa3b2", font: { size: 11 } },
            grid: { color: "rgba(255,255,255,0.06)" },
          },
        },
      },
    });
  }

  return { renderWeightChart, renderExerciseChart };
})();
