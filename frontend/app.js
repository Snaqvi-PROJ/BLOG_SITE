(() => {
  const apiBase = `${window.COMMONPLACE_API_BASE.replace(/\/+$/, "")}/api/v1`;
  const tokenKey = "commonplace-api-token";
  const app = document.getElementById("app");
  let token = localStorage.getItem(tokenKey);
  let currentUser = null;
  let notice = null;

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  function setNotice(message, category = "info") {
    notice = { message, category };
  }

  async function api(path, options = {}) {
    const headers = { Accept: "application/json", ...options.headers };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (options.body !== undefined) headers["Content-Type"] = "application/json";

    const response = await fetch(`${apiBase}${path}`, {
      ...options,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
    let result;
    try {
      result = await response.json();
    } catch {
      throw new Error(`Backend returned an unreadable response (${response.status}).`);
    }
    if (!response.ok) {
      if (response.status === 401 && token) {
        token = null;
        currentUser = null;
        localStorage.removeItem(tokenKey);
      }
      const error = new Error(result.error || `Request failed (${response.status}).`);
      error.status = response.status;
      throw error;
    }
    return result;
  }

  function shell(content) {
    const nav = currentUser
      ? `<a href="#/">Stories</a>
         <a href="#/posts/new">Write</a>
         <a href="#/password">Reset password</a>
         ${currentUser.is_admin ? '<a href="#/admin/users">Manage accounts</a>' : ""}
         <span class="nav-email">${escapeHtml(currentUser.email)}</span>
         <button class="nav-button" type="button" data-logout>Log out</button>`
      : `<a href="#/">Stories</a><a href="#/login">Log in</a><a class="nav-cta" href="#/register">Join</a>`;
    const message = notice
      ? `<div class="flash-list"><p class="flash flash-${escapeHtml(notice.category)}" role="status">${escapeHtml(notice.message)}</p></div>`
      : "";
    notice = null;
    app.innerHTML = `
      <header class="site-header">
        <a class="brand" href="#/">Commonplace</a>
        <nav aria-label="Main navigation">${nav}</nav>
      </header>
      <main>${message}${content}</main>
      <footer class="site-footer">A small corner of the internet for good stories.</footer>`;
  }

  function formError(form, error) {
    const output = form.querySelector("[data-form-error]");
    if (output) output.textContent = error.message;
  }

  function showError(error) {
    shell(`<section class="error-page"><h1>Something went wrong.</h1><p>${escapeHtml(error.message)}</p><a class="read-link" href="#/">Back to stories</a></section>`);
  }

  async function renderHome() {
    const { posts } = await api("/posts");
    const cards = posts.map((post) => `
      <article class="story-card">
        <p class="story-meta">${escapeHtml(new Date(post.created_at).toLocaleDateString())} · ${escapeHtml(post.author_email)}</p>
        <h3><a href="#/posts/${post.id}">${escapeHtml(post.title)}</a></h3>
        <p class="story-excerpt">${escapeHtml(post.body.slice(0, 190))}</p>
        <a class="read-link" href="#/posts/${post.id}">Read story <span aria-hidden="true">→</span></a>
      </article>`).join("");
    shell(`
      <section class="hero">
        <p class="eyebrow">Stories worth sharing</p>
        <h1>Ideas, notes, and<br>things we’ve learned.</h1>
        <p class="hero-copy">A community space to put your thoughts into words and find a fresh perspective.</p>
        ${currentUser
          ? '<a class="button button-primary" href="#/posts/new">Write your story <span aria-hidden="true">→</span></a>'
          : '<a class="button button-primary" href="#/register">Share your first story <span aria-hidden="true">→</span></a>'}
      </section>
      <section class="stories" aria-labelledby="stories-heading">
        <div class="section-heading">
          <div><p class="eyebrow">From the community</p><h2 id="stories-heading">Latest stories</h2></div>
          <span class="story-count">${posts.length} ${posts.length === 1 ? "story" : "stories"}</span>
        </div>
        ${posts.length
          ? `<div class="story-grid">${cards}</div>`
          : `<div class="empty-state"><span class="empty-mark" aria-hidden="true">✳</span><h3>The first story is yours.</h3><p>There’s nothing here just yet. Start the conversation with something you’ve been meaning to share.</p></div>`}
      </section>`);
  }

  function renderAuthForm(mode) {
    const isRegister = mode === "register";
    shell(`
      <section class="form-card">
        <p class="eyebrow">${isRegister ? "Make yourself at home" : "Welcome back"}</p>
        <h1>${isRegister ? "Join the conversation." : "Pick up where you left off."}</h1>
        <form data-auth-form="${mode}">
          <p class="field"><label for="email">Email</label><input id="email" name="email" type="email" autocomplete="email" required maxlength="254"></p>
          <p class="field"><label for="password">Password</label><input id="password" name="password" type="password" autocomplete="${isRegister ? "new-password" : "current-password"}" minlength="${isRegister ? 10 : 1}" maxlength="128" required>${isRegister ? '<small>Use at least 10 characters.</small>' : ""}</p>
          ${isRegister ? '<p class="field"><label for="confirm-password">Confirm password</label><input id="confirm-password" name="confirm-password" type="password" autocomplete="new-password" required></p>' : ""}
          <p class="field-error" data-form-error role="alert"></p>
          <button class="button button-primary" type="submit">${isRegister ? "Create account" : "Log in"}</button>
        </form>
        ${isRegister
          ? '<p class="form-switch">Already a member? <a href="#/login">Log in</a></p>'
          : '<p class="form-switch">Forgot your password? Contact the site administrator to verify your identity and request a reset.</p><p class="form-switch">New here? <a href="#/register">Create an account</a></p>'}
      </section>`);
  }

  async function renderPost(postId) {
    const { post } = await api(`/posts/${postId}`);
    shell(`
      <article class="article">
        <a class="back-link" href="#/">← All stories</a>
        <p class="eyebrow">A story from the community</p>
        <h1>${escapeHtml(post.title)}</h1>
        <p class="article-meta">By ${escapeHtml(post.author_email)} · ${escapeHtml(new Date(post.created_at).toLocaleDateString())}</p>
        <div class="article-body">${escapeHtml(post.body)}</div>
        ${post.can_edit ? `<div class="article-actions"><a class="button button-secondary" href="#/posts/${post.id}/edit">Edit story</a><button class="button button-danger" type="button" data-delete-post="${post.id}">Delete</button></div>` : ""}
      </article>`);
  }

  async function renderPostForm(postId = null) {
    const post = postId ? (await api(`/posts/${postId}`)).post : null;
    shell(`
      <section class="editor">
        <a class="back-link" href="${post ? `#/posts/${post.id}` : "#/"}">← Back to stories</a>
        <p class="eyebrow">Your words, your space</p>
        <h1>${post ? "Edit post" : "Write a post"}</h1>
        <p class="muted">Take your time. A good story starts wherever you are.</p>
        <form data-post-form="${post ? post.id : "new"}">
          <div class="field"><label for="title">Title</label><input id="title" name="title" maxlength="160" required value="${escapeHtml(post?.title || "")}"></div>
          <div class="field"><label for="body">Your story</label><textarea id="body" name="body" rows="14" maxlength="20000" required>${escapeHtml(post?.body || "")}</textarea></div>
          <p class="field-error" data-form-error role="alert"></p>
          <button class="button button-primary" type="submit">${post ? "Save changes" : "Publish post"}</button>
        </form>
      </section>`);
  }

  function renderPasswordForm() {
    if (!currentUser) {
      location.hash = "#/login";
      return;
    }
    shell(`
      <section class="form-card">
        <p class="eyebrow">Account security</p>
        <h1>Choose a new password.</h1>
        <p class="muted">Use at least 10 characters.</p>
        <form data-password-form>
          <div class="field"><label for="new-password">New password</label><input id="new-password" name="new-password" type="password" autocomplete="new-password" minlength="10" maxlength="128" required></div>
          <p class="field-error" data-form-error role="alert"></p>
          <button class="button button-primary" type="submit">Reset password</button>
        </form>
      </section>`);
  }

  async function renderAdminUsers() {
    if (!currentUser?.is_admin) {
      location.hash = "#/";
      setNotice("Administrator access required.", "error");
      return;
    }
    const { users } = await api("/admin/users");
    const rows = users.map((user) => `
      <li class="admin-account">
        <div><strong>${escapeHtml(user.email)}</strong><span>${user.is_active ? "Enabled" : "Disabled"}${user.is_admin ? " · Administrator" : ""}</span></div>
        ${user.is_admin
          ? '<a href="#/password">Change your password</a>'
          : `<a href="#/admin/users/${user.id}/reset-password">Reset password</a>`}
        ${user.is_admin ? "" : `<button class="button button-secondary" type="button" data-toggle-user="${user.id}" data-next-state="${!user.is_active}">${user.is_active ? "Disable" : "Enable"}</button>`}
      </li>`).join("");
    shell(`
      <section class="editor">
        <p class="eyebrow">Administrator</p>
        <h1>Manage accounts.</h1>
        <p class="muted">Enable or disable accounts and reset passwords after verifying each request.</p>
        <ul class="account-list">${rows || "<li>No accounts found.</li>"}</ul>
      </section>`);
  }

  async function renderAdminReset(userId) {
    if (!currentUser?.is_admin) {
      location.hash = "#/";
      setNotice("Administrator access required.", "error");
      return;
    }
    const { users } = await api("/admin/users");
    const user = users.find((item) => item.id === Number(userId));
    if (!user) throw new Error("Account not found.");
    shell(`
      <section class="form-card">
        <p class="eyebrow">Administrator</p>
        <h1>Reset password.</h1>
        <p class="muted">Account: ${escapeHtml(user.email)}</p>
        <form data-admin-password-form="${user.id}">
          <div class="field"><label for="new-password">New password</label><input id="new-password" name="new-password" type="password" autocomplete="new-password" minlength="10" maxlength="128" required></div>
          <p class="field-error" data-form-error role="alert"></p>
          <button class="button button-primary" type="submit">Set new password</button>
        </form>
      </section>`);
  }

  async function render() {
    const route = window.location.hash.slice(1) || "/";
    try {
      if (route === "/") return await renderHome();
      if (route === "/login" || route === "/register") return renderAuthForm(route.slice(1));
      if (route === "/posts/new") return currentUser ? renderPostForm() : (location.hash = "#/login");
      if (route === "/password") return renderPasswordForm();
      if (route === "/admin/users") return await renderAdminUsers();

      let match = route.match(/^\/posts\/(\d+)$/);
      if (match) return await renderPost(match[1]);
      match = route.match(/^\/posts\/(\d+)\/edit$/);
      if (match) return currentUser ? await renderPostForm(match[1]) : (location.hash = "#/login");
      match = route.match(/^\/admin\/users\/(\d+)\/reset-password$/);
      if (match) return await renderAdminReset(match[1]);
      throw new Error("Page not found.");
    } catch (error) {
      showError(error);
    }
  }

  document.addEventListener("submit", async (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    event.preventDefault();

    try {
      if (form.matches("[data-auth-form]")) {
        const mode = form.dataset.authForm;
        const values = new FormData(form);
        const email = values.get("email");
        const password = values.get("password");
        if (mode === "register" && password !== values.get("confirm-password")) {
          throw new Error("Passwords must match.");
        }
        const result = await api(`/auth/${mode}`, { method: "POST", body: { email, password } });
        token = result.token;
        currentUser = result.user;
        localStorage.setItem(tokenKey, token);
        setNotice(mode === "register" ? "Your account is ready. Welcome!" : "You are now logged in.", "success");
        location.hash = "#/";
      } else if (form.matches("[data-post-form]")) {
        const values = new FormData(form);
        const postId = form.dataset.postForm;
        const method = postId === "new" ? "POST" : "PATCH";
        const path = postId === "new" ? "/posts" : `/posts/${postId}`;
        const result = await api(path, {
          method,
          body: { title: values.get("title"), body: values.get("body") },
        });
        const id = result.post.id;
        setNotice(postId === "new" ? "Your post has been published." : "Your post has been updated.", "success");
        location.hash = `#/posts/${id}`;
      } else if (form.matches("[data-password-form]")) {
        const values = new FormData(form);
        await api("/auth/password", { method: "POST", body: { new_password: values.get("new-password") } });
        token = null;
        currentUser = null;
        localStorage.removeItem(tokenKey);
        setNotice("Your password has been updated. Please log in again.", "success");
        location.hash = "#/login";
      } else if (form.matches("[data-admin-password-form]")) {
        const values = new FormData(form);
        await api(`/admin/users/${form.dataset.adminPasswordForm}/password`, {
          method: "POST",
          body: { new_password: values.get("new-password") },
        });
        setNotice("The account password has been reset.", "success");
        location.hash = "#/admin/users";
      }
    } catch (error) {
      formError(form, error);
    }
  });

  document.addEventListener("click", async (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) return;

    if (target.closest("[data-logout]")) {
      token = null;
      currentUser = null;
      localStorage.removeItem(tokenKey);
      setNotice("You have been logged out.", "info");
      location.hash = "#/";
      return;
    }

    const deleteButton = target.closest("[data-delete-post]");
    if (deleteButton) {
      if (!window.confirm("Delete this story? This cannot be undone.")) return;
      try {
        await api(`/posts/${deleteButton.dataset.deletePost}`, { method: "DELETE" });
        setNotice("Your post has been deleted.", "success");
        location.hash = "#/";
      } catch (error) {
        showError(error);
      }
      return;
    }

    const toggleButton = target.closest("[data-toggle-user]");
    if (toggleButton) {
      try {
        await api(`/admin/users/${toggleButton.dataset.toggleUser}/status`, {
          method: "PATCH",
          body: { is_active: toggleButton.dataset.nextState === "true" },
        });
        setNotice(`Account ${toggleButton.dataset.nextState === "true" ? "enabled" : "disabled"}.`, "success");
        await render();
      } catch (error) {
        showError(error);
      }
    }
  });

  async function initialize() {
    if (token) {
      try {
        currentUser = (await api("/auth/me")).user;
      } catch (error) {
        if (error.status !== 401) {
          showError(error);
          return;
        }
        token = null;
        currentUser = null;
        localStorage.removeItem(tokenKey);
        setNotice("Your session expired. Please log in again.", "info");
      }
    }
    await render();
  }

  window.addEventListener("hashchange", render);
  initialize();
})();
