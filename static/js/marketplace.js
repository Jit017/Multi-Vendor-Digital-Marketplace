function getCookie(name) {
  const m = document.cookie.match("(^|;) ?" + name + "=([^;]*)(;|$)");
  return m ? decodeURIComponent(m[2]) : null;
}

function api(path, opts = {}) {
  const headers = Object.assign(
    { Accept: "application/json" },
    opts.headers || {}
  );
  const method = (opts.method || "GET").toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const ct = getCookie("csrftoken");
    if (ct) headers["X-CSRFToken"] = ct;
  }
  return fetch("/api" + path, Object.assign({}, opts, { headers, credentials: "same-origin" }));
}

async function initProductList(form, grid, statusEl, categorySelect) {
  const catRes = await api("/categories/");
  const cats = await catRes.json();
  const catList = Array.isArray(cats) ? cats : cats.results || [];
  catList.forEach((c) => {
    const o = document.createElement("option");
    o.value = c.slug;
    o.textContent = c.name;
    categorySelect.appendChild(o);
  });

  async function load() {
    statusEl.textContent = "Loading…";
    const params = new URLSearchParams(new FormData(form));
    const qs = params.toString();
    const res = await api("/products/?" + qs);
    const data = await res.json();
    const items = data.results || data;
    grid.innerHTML = "";
    items.forEach((p) => {
      const el = document.createElement("article");
      el.className = "product-card";
      const img = p.preview_image
        ? `<img src="${p.preview_image}" alt="">`
        : "";
      el.innerHTML = `
        ${img}
        <h3><a href="/products/${p.slug}/">${escapeHtml(p.title)}</a></h3>
        <p class="price">$${p.price}</p>
        <p class="meta">${escapeHtml(p.vendor_username || "")}</p>`;
      grid.appendChild(el);
    });
    statusEl.textContent = items.length ? "" : "No products match.";
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    load();
  });
  load();
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

async function addToCart(productId) {
  const res = await api("/cart/add/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ product_id: Number(productId), quantity: 1 }),
  });
  if (!res.ok) {
    alert("Could not add to cart (login required or product unavailable).");
    return;
  }
  location.reload();
}

async function initCartPage(root) {
  const res = await api("/cart/");
  if (res.status === 401) {
    root.innerHTML = '<p><a href="/accounts/login/">Login</a> to view your cart.</p>';
    return;
  }
  const cart = await res.json();
  if (!cart.items || !cart.items.length) {
    root.innerHTML = "<p>Your cart is empty.</p>";
    return;
  }
  root.innerHTML = "";
  cart.items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "product-card";
    row.style.marginBottom = "0.75rem";
    row.innerHTML = `
      <strong>${escapeHtml(item.product_title)}</strong>
      <p>Qty: ${item.quantity} · $${item.line_total}</p>
      <button type="button" data-pid="${item.product}">Remove</button>`;
    row.querySelector("button").addEventListener("click", async () => {
      await api("/cart/remove/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ product_id: item.product }),
      });
      initCartPage(root);
    });
    root.appendChild(row);
  });
  const sub = document.createElement("p");
  sub.innerHTML = `<strong>Subtotal:</strong> $${cart.subtotal}`;
  root.appendChild(sub);
}

async function loadReviews(slug, reviewsEl) {
  const res = await api(`/products/${slug}/reviews/`);
  if (!res.ok) return;
  const revs = await res.json();
  reviewsEl.innerHTML = "";
  (Array.isArray(revs) ? revs : []).forEach((r) => {
    const p = document.createElement("p");
    p.textContent = `${r.username}: ${r.rating}★ — ${r.comment || ""}`;
    reviewsEl.appendChild(p);
  });
}

async function initProductDetail(slug, reviewsEl, reviewForm) {
  await loadReviews(slug, reviewsEl);
  if (reviewForm && !reviewForm.dataset.bound) {
    reviewForm.dataset.bound = "1";
    reviewForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(reviewForm);
      const body = {
        rating: Number(fd.get("rating")),
        comment: fd.get("comment") || "",
      };
      const r = await api(`/products/${slug}/reviews/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!r.ok) {
        alert("Review failed (purchase required).");
        return;
      }
      reviewForm.reset();
      await loadReviews(slug, reviewsEl);
    });
  }
}

window.initProductList = initProductList;
window.initCartPage = initCartPage;
window.initProductDetail = initProductDetail;
window.addToCart = addToCart;
