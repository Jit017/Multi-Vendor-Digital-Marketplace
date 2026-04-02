function getCookie(name) {
  const m = document.cookie.match("(^|;) ?" + name + "=([^;]*)(;|$)");
  return m ? decodeURIComponent(m[2]) : null;
}

let lastNotifId = 0;

function showToast(msg) {
  const t = document.getElementById("toast");
  if (!t) return;
  t.textContent = msg;
  t.style.display = "block";
  setTimeout(() => {
    t.style.display = "none";
  }, 4000);
}

async function pollNotifications() {
  const qs = lastNotifId ? "?since=" + lastNotifId : "";
  const res = await fetch("/api/vendor/notifications/" + qs, {
    credentials: "same-origin",
    headers: { Accept: "application/json", "X-CSRFToken": getCookie("csrftoken") || "" },
  });
  if (!res.ok) return;
  const data = await res.json();
  if (!Array.isArray(data) || !data.length) return;
  const newest = data[0];
  if (newest && newest.id > lastNotifId) {
    if (lastNotifId > 0) {
      data
        .filter((n) => n.id > lastNotifId)
        .forEach((n) => showToast(`New sale: ${n.product} ($${n.amount})`));
    }
    lastNotifId = Math.max(...data.map((n) => n.id));
  }
}

async function loadAnalytics() {
  const res = await fetch("/api/vendor/analytics/", { credentials: "same-origin" });
  if (!res.ok) {
    document.getElementById("metrics").innerHTML =
      "<p>Analytics require an approved vendor account with completed Stripe onboarding.</p>";
    return;
  }
  const d = await res.json();
  const m = d.metrics || {};
  document.getElementById("metrics").innerHTML = `
    <p><strong>Revenue (12 mo):</strong> $${m.total_revenue}</p>
    <p><strong>Units sold:</strong> ${m.units_sold}</p>
    <p><strong>Average order value:</strong> $${m.average_order_value}</p>`;

  const wlabels = (d.weekly || []).map((r) => String(r.b).slice(0, 10));
  const wdata = (d.weekly || []).map((r) => parseFloat(r.revenue) || 0);
  new Chart(document.getElementById("chart-week"), {
    type: "line",
    data: {
      labels: wlabels,
      datasets: [{ label: "Daily revenue (7d)", data: wdata, tension: 0.2 }],
    },
    options: { responsive: true, plugins: { legend: { labels: { color: "#e7ecf3" } } }, scales: { x: { ticks: { color: "#8b9cb3" } }, y: { ticks: { color: "#8b9cb3" } } } },
  });

  const mlabels = (d.monthly || []).map((r) => String(r.b).slice(0, 10));
  const mdata = (d.monthly || []).map((r) => parseFloat(r.revenue) || 0);
  new Chart(document.getElementById("chart-month"), {
    type: "bar",
    data: {
      labels: mlabels,
      datasets: [{ label: "Daily revenue (30d)", data: mdata }],
    },
    options: { responsive: true, plugins: { legend: { labels: { color: "#e7ecf3" } } }, scales: { x: { ticks: { color: "#8b9cb3" } }, y: { ticks: { color: "#8b9cb3" } } } },
  });

  const ylabels = (d.yearly || []).map((r) => String(r.b).slice(0, 7));
  const ydata = (d.yearly || []).map((r) => parseFloat(r.revenue) || 0);
  new Chart(document.getElementById("chart-year"), {
    type: "bar",
    data: {
      labels: ylabels,
      datasets: [{ label: "Monthly revenue (12 mo)", data: ydata }],
    },
    options: { responsive: true, plugins: { legend: { labels: { color: "#e7ecf3" } } }, scales: { x: { ticks: { color: "#8b9cb3" } }, y: { ticks: { color: "#8b9cb3" } } } },
  });
}

loadAnalytics();
setInterval(pollNotifications, 15000);
pollNotifications();
