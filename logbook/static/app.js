document.addEventListener("DOMContentLoaded", () => {
  const forms = document.querySelectorAll("form[data-confirm]");
  forms.forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm") || "実行しますか？";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  const canvas = document.getElementById("daily-qso-chart");
  if (canvas && window.Chart) {
    const labels = JSON.parse(canvas.dataset.labels || "[]");
    const values = JSON.parse(canvas.dataset.values || "[]");
    const maxValue = values.length > 0 ? Math.max(...values) : 0;

    new window.Chart(canvas, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "交信件数",
            data: values,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            suggestedMax: maxValue + 1,
            ticks: {
              precision: 0,
            },
          },
          x: {
            ticks: {
              autoSkip: true,
              maxTicksLimit: 10,
            },
          },
        },
      },
    });
  }
});
