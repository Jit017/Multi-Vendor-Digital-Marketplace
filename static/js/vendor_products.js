function getCookie(name) {
  const m = document.cookie.match("(^|;) ?" + name + "=([^;]*)(;|$)");
  return m ? decodeURIComponent(m[2]) : null;
}

async function loadMine() {
  const res = await fetch("/api/products/?mine=1", { credentials: "same-origin" });
  const data = await res.json();
  const items = data.results || data;
  const root = document.getElementById("product-table");
  if (!items.length) {
    root.innerHTML = "<p>No products yet.</p>";
    return;
  }
  root.innerHTML =
    "<table class='product-card' style='width:100%'><thead><tr><th>Title</th><th>Status</th><th>Price</th></tr></thead><tbody></tbody></table>";
  const tb = root.querySelector("tbody");
  items.forEach((p) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td><a href="/products/${p.slug}/">${p.title}</a></td><td>${p.status}</td><td>$${p.price}</td>`;
    tb.appendChild(tr);
  });
}

document.getElementById("create-product")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const fd = new FormData(form);
  const res = await fetch("/api/products/", {
    method: "POST",
    headers: { "X-CSRFToken": getCookie("csrftoken") },
    body: fd,
    credentials: "same-origin",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    alert("Error: " + JSON.stringify(err));
    return;
  }
  form.reset();
  loadMine();
});

document.getElementById("csv-import")?.addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const fd = new FormData();
  fd.append("file", f);
  const res = await fetch("/api/products/import_csv/", {
    method: "POST",
    headers: { "X-CSRFToken": getCookie("csrftoken") },
    body: fd,
    credentials: "same-origin",
  });
  const d = await res.json().catch(() => ({}));
  alert("Imported: " + (d.created ?? "?"));
  loadMine();
  e.target.value = "";
});

loadMine();
