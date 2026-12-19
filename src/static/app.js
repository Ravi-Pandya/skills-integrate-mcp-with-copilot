document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const messageDiv = document.getElementById("message");
  const loginToggle = document.getElementById("login-toggle");
  const logoutButton = document.getElementById("logout-button");
  const loginForm = document.getElementById("teacher-login-form");
  const cancelLoginButton = document.getElementById("cancel-login");
  const authMessage = document.getElementById("auth-message");
  const teacherOnlyMessage = document.getElementById("teacher-only-message");

  let teacherAuthenticated = false;
  let csrfToken = "";

  function showMessage(element, text, kind) {
    element.textContent = text;
    element.className = kind;
    element.classList.remove("hidden");
  }

  function escapeHtml(value) {
    const element = document.createElement("span");
    element.textContent = value;
    return element.innerHTML;
  }

  function updateAuthControls(authenticated) {
    teacherAuthenticated = authenticated;
    loginToggle.hidden = authenticated;
    logoutButton.hidden = !authenticated;
    loginForm.hidden = authenticated;
    signupForm.hidden = !authenticated;
    teacherOnlyMessage.hidden = authenticated;
  }

  async function checkAuthStatus() {
    const response = await fetch("/auth/status");
    if (!response.ok) {
      throw new Error("Teacher authentication is not available.");
    }

    const result = await response.json();
    csrfToken = result.csrf_token || "";
    updateAuthControls(result.authenticated);
  }

  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) {
        throw new Error("Failed to load activities.");
      }

      const activities = await response.json();
      activitiesList.innerHTML = "";
      activitySelect.innerHTML =
        '<option value="">-- Select an activity --</option>';

      Object.entries(activities).forEach(([name, details]) => {
        const activityCard = document.createElement("div");
        activityCard.className = "activity-card";

        const spotsLeft =
          details.max_participants - details.participants.length;
        const participantsHTML =
          details.participants.length > 0
            ? `<div class="participants-section">
              <h5>Participants:</h5>
              <ul class="participants-list">
                ${details.participants
                  .map(
                    (email) =>
                      `<li><span class="participant-email">${escapeHtml(email)}</span>${
                        teacherAuthenticated
                          ? `<button class="delete-btn" data-activity="${escapeHtml(name)}" data-email="${escapeHtml(email)}" aria-label="Unregister ${escapeHtml(email)} from ${escapeHtml(name)}">Remove</button>`
                          : ""
                      }</li>`
                  )
                  .join("")}
              </ul>
            </div>`
            : "<p><em>No participants yet</em></p>";

        activityCard.innerHTML = `
          <h4>${escapeHtml(name)}</h4>
          <p>${escapeHtml(details.description)}</p>
          <p><strong>Schedule:</strong> ${escapeHtml(details.schedule)}</p>
          <p><strong>Availability:</strong> ${spotsLeft} spots left</p>
          <div class="participants-container">
            ${participantsHTML}
          </div>
        `;

        activitiesList.appendChild(activityCard);

        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        activitySelect.appendChild(option);
      });

      document.querySelectorAll(".delete-btn").forEach((button) => {
        button.addEventListener("click", handleUnregister);
      });
    } catch (error) {
      activitiesList.innerHTML =
        "<p>Failed to load activities. Please try again later.</p>";
      console.error("Error fetching activities:", error);
    }
  }

  async function sendMutation(url, method, errorFallback) {
    const response = await fetch(url, {
      method,
      headers: { "X-CSRF-Token": csrfToken },
    });
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || errorFallback);
    }
    return result;
  }

  async function handleUnregister(event) {
    const button = event.currentTarget;
    const activity = button.getAttribute("data-activity");
    const email = button.getAttribute("data-email");

    try {
      const result = await sendMutation(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        "DELETE",
        "Failed to unregister."
      );
      showMessage(messageDiv, result.message, "success");
      await fetchActivities();
    } catch (error) {
      showMessage(messageDiv, error.message, "error");
      console.error("Error unregistering:", error);
    }
  }

  loginToggle.addEventListener("click", () => {
    loginForm.hidden = false;
    document.getElementById("teacher-username").focus();
  });

  cancelLoginButton.addEventListener("click", () => {
    loginForm.reset();
    loginForm.hidden = true;
    authMessage.classList.add("hidden");
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const username = document.getElementById("teacher-username").value;
    const password = document.getElementById("teacher-password").value;

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Unable to log in.");
      }

      loginForm.reset();
      await checkAuthStatus();
      authMessage.classList.add("hidden");
      await fetchActivities();
    } catch (error) {
      showMessage(authMessage, error.message, "error");
      console.error("Error logging in:", error);
    }
  });

  logoutButton.addEventListener("click", async () => {
    try {
      await sendMutation("/auth/logout", "POST", "Unable to log out.");
      csrfToken = "";
      updateAuthControls(false);
      await fetchActivities();
    } catch (error) {
      showMessage(authMessage, error.message, "error");
      console.error("Error logging out:", error);
    }
  });

  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = document.getElementById("email").value;
    const activity = activitySelect.value;

    try {
      const result = await sendMutation(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        "POST",
        "Unable to register student."
      );
      showMessage(messageDiv, result.message, "success");
      signupForm.reset();
      await fetchActivities();
    } catch (error) {
      showMessage(messageDiv, error.message, "error");
      console.error("Error signing up:", error);
    }
  });

  checkAuthStatus()
    .catch((error) => {
      updateAuthControls(false);
      loginToggle.disabled = true;
      showMessage(authMessage, error.message, "error");
      console.error("Error checking teacher login:", error);
    })
    .finally(fetchActivities);
});
