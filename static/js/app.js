async function getCsrf() {
  const response = await fetch("/api/csrf");
  const data = await response.json();
  return data.csrfToken;
}
async function api(url, method, body) {
  const token = await getCsrf();
  const response = await fetch(url, {
    method, headers: {"Content-Type":"application/json", "X-CSRF-Token":token},
    body: body ? JSON.stringify(body) : undefined
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.message || "Something went wrong.");
  return data;
}
function showMessage(message, type="error") {
  const box = document.getElementById("message");
  if (box) { box.textContent = message; box.className = "message " + type; }
}
document.querySelectorAll("[data-toggle]").forEach(button => button.addEventListener("click", () => {
  const input = document.getElementById(button.dataset.toggle);
  input.type = input.type === "password" ? "text" : "password";
  button.textContent = input.type === "password" ? "Show" : "Hide";
}));
const loginForm = document.getElementById("loginForm");
if (loginForm) loginForm.addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const result = await api("/api/login", "POST", {
      email: document.getElementById("email").value,
      password: document.getElementById("password").value
    });
    location.href = result.redirect;
  } catch (error) { showMessage(error.message); }
});
const registerForm = document.getElementById("registerForm");
if (registerForm) registerForm.addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const result = await api("/api/register", "POST", {
      fullName: document.getElementById("fullName").value,
      email: document.getElementById("email").value,
      phone: document.getElementById("phone").value,
      password: document.getElementById("password").value,
      confirmPassword: document.getElementById("confirmPassword").value
    });
    location.href = result.redirect;
  } catch (error) { showMessage(error.message); }
});
async function loadProfile() {
  try {
    const response = await fetch("/api/profile");
    if (response.status === 401) { location.href = "/login"; return; }
    const data = await response.json(), user = data.user;
    document.getElementById("welcome").textContent = `Welcome back, ${user.fullName.split(" ")[0]}`;
    document.getElementById("profileName").textContent = user.fullName;
    document.getElementById("profileEmail").textContent = user.email;
    document.getElementById("avatar").textContent = user.fullName.charAt(0).toUpperCase();
    document.getElementById("editName").value = user.fullName;
    document.getElementById("editEmail").value = user.email;
    document.getElementById("editPhone").value = user.phone;
  } catch { showMessage("Unable to load your profile."); }
}
if (document.body.dataset.page === "profile") loadProfile();
const profileForm = document.getElementById("profileForm");
if (profileForm) profileForm.addEventListener("submit", async event => {
  event.preventDefault();
  try {
    await api("/api/profile", "PUT", {
      fullName: document.getElementById("editName").value,
      phone: document.getElementById("editPhone").value
    });
    showMessage("Profile updated successfully.", "success");
    loadProfile();
  } catch (error) { showMessage(error.message); }
});
const logoutBtn = document.getElementById("logoutBtn");
if (logoutBtn) logoutBtn.addEventListener("click", async () => {
  try { const result = await api("/api/logout", "POST"); location.href = result.redirect; }
  catch (error) { showMessage(error.message); }
});
