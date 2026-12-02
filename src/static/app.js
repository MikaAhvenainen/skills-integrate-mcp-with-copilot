document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const messageDiv = document.getElementById("message");
  const accountButton = document.getElementById("account-button");
  const accountMenu = document.getElementById("account-menu");
  const loginButton = document.getElementById("login-button");
  const logoutButton = document.getElementById("logout-button");
  const loginDialog = document.getElementById("login-dialog");
  const loginForm = document.getElementById("login-form");
  const loginMessage = document.getElementById("login-message");
  const teacherNote = document.getElementById("teacher-note");
  let isTeacher = false;

  function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, (character) => {
      const entities = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      };
      return entities[character];
    });
  }

  function csrfToken() {
    const cookie = document.cookie
      .split("; ")
      .find((item) => item.startsWith("teacher_csrf="));
    return cookie ? decodeURIComponent(cookie.slice("teacher_csrf=".length)) : "";
  }

  function updateAccountUI() {
    loginButton.hidden = isTeacher;
    logoutButton.hidden = !isTeacher;
    signupForm.hidden = !isTeacher;
    teacherNote.hidden = isTeacher;
    accountButton.setAttribute(
      "aria-label",
      isTeacher ? "Teacher account, signed in" : "Teacher account, signed out"
    );
  }

  async function fetchAuthStatus() {
    try {
      const response = await fetch("/auth/status");
      if (!response.ok) {
        throw new Error(`Authentication status failed: ${response.status}`);
      }
      const status = await response.json();
      isTeacher = status.is_teacher;
    } catch (error) {
      isTeacher = false;
      console.error("Error checking teacher session:", error);
    }
    updateAccountUI();
  }

  function showMessage(text, kind) {
    messageDiv.textContent = text;
    messageDiv.className = kind;
    messageDiv.classList.remove("hidden");
    setTimeout(() => messageDiv.classList.add("hidden"), 5000);
  }

  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) {
        throw new Error(`Activity request failed: ${response.status}`);
      }
      const activities = await response.json();
      activitiesList.innerHTML = "";

      activitySelect
        .querySelectorAll("option:not(:first-child)")
        .forEach((option) => option.remove());

      Object.entries(activities).forEach(([name, details]) => {
        const activityCard = document.createElement("div");
        activityCard.className = "activity-card";
        const safeName = escapeHTML(name);
        const spotsLeft =
          details.max_participants - details.participants.length;
        const participantsHTML =
          details.participants.length > 0
            ? `<div class="participants-section">
                <h5>Participants:</h5>
                <ul class="participants-list">
                  ${details.participants
                    .map(
                      (email) => `<li>
                        <span class="participant-email">${escapeHTML(email)}</span>
                        ${
                          isTeacher
                            ? `<button class="delete-btn" data-activity="${safeName}" data-email="${escapeHTML(email)}" aria-label="Unregister ${escapeHTML(email)} from ${safeName}">Remove</button>`
                            : ""
                        }
                      </li>`
                    )
                    .join("")}
                </ul>
              </div>`
            : "<p><em>No participants yet</em></p>";

        activityCard.innerHTML = `
          <h4>${safeName}</h4>
          <p>${escapeHTML(details.description)}</p>
          <p><strong>Schedule:</strong> ${escapeHTML(details.schedule)}</p>
          <p><strong>Availability:</strong> ${spotsLeft} spots left</p>
          <div class="participants-container">${participantsHTML}</div>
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

  async function handleUnregister(event) {
    const button = event.currentTarget;
    const activity = button.getAttribute("data-activity");
    const email = button.getAttribute("data-email");

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        {
          method: "DELETE",
          headers: { "X-CSRF-Token": csrfToken() },
        }
      );
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Unable to unregister student");
      }
      showMessage(result.message, "success");
      await fetchActivities();
    } catch (error) {
      showMessage(error.message || "Failed to unregister. Please try again.", "error");
      console.error("Error unregistering:", error);
    }
  }

  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!isTeacher) {
      showMessage("Sign in as a teacher to manage registrations.", "error");
      return;
    }

    const email = document.getElementById("email").value;
    const activity = activitySelect.value;
    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        {
          method: "POST",
          headers: { "X-CSRF-Token": csrfToken() },
        }
      );
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Unable to register student");
      }
      showMessage(result.message, "success");
      signupForm.reset();
      await fetchActivities();
    } catch (error) {
      showMessage(error.message || "Failed to sign up. Please try again.", "error");
      console.error("Error signing up:", error);
    }
  });

  accountButton.addEventListener("click", () => {
    accountMenu.hidden = !accountMenu.hidden;
    accountButton.setAttribute("aria-expanded", String(!accountMenu.hidden));
  });

  loginButton.addEventListener("click", () => {
    accountMenu.hidden = true;
    loginMessage.textContent = "";
    loginDialog.showModal();
  });

  document
    .getElementById("close-login")
    .addEventListener("click", () => loginDialog.close());

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginMessage.textContent = "";
    const formData = new FormData(loginForm);
    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: formData.get("username"),
          password: formData.get("password"),
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Unable to sign in");
      }

      loginForm.reset();
      loginDialog.close();
      await fetchAuthStatus();
      await fetchActivities();
      showMessage(result.message, "success");
    } catch (error) {
      loginMessage.textContent = error.message || "Unable to sign in.";
    }
  });

  logoutButton.addEventListener("click", async () => {
    try {
      const response = await fetch("/auth/logout", {
        method: "POST",
        headers: { "X-CSRF-Token": csrfToken() },
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Unable to sign out");
      }
      isTeacher = false;
      updateAccountUI();
      accountMenu.hidden = true;
      await fetchActivities();
      showMessage(result.message, "success");
    } catch (error) {
      showMessage(error.message || "Unable to sign out.", "error");
      console.error("Error logging out:", error);
    }
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".account-menu-container")) {
      accountMenu.hidden = true;
      accountButton.setAttribute("aria-expanded", "false");
    }
  });

  fetchAuthStatus().then(fetchActivities);
});
