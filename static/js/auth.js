const successMessage = document.getElementById("success-message");
const errorMessage = document.getElementById("error-message");

function handleSignUp() {
  const form = document.querySelector("#signUpModal form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const formData = {
      name: form.name.value,
      email: form.email.value,
      password: form.password.value,
    };

    try {
      const response = await fetch("/auth/sign-up", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Requested-With": "XMLHttpRequest" // Identify AJAX requests
        },
        body: JSON.stringify(formData),
      });

      if (response.ok || response.status === 303) {
        // Registration successful, redirect to assistant (or PayPal if plan selected)
        const urlParams = new URLSearchParams(window.location.search);
        const plan = urlParams.get('plan');
        const amount = urlParams.get('amount');
        
        if (plan && amount) {
          // Redirect to PayPal subscription page
          window.location.href = `/account/subscribe?plan=${plan}&amount=${amount}`;
        } else {
          // Redirect to assistant
          window.location.href = "/assistant";
        }
      } else {
        const errorData = await response.json();
        console.log(errorData);
        errorMessage.classList.remove("hidden");
        errorMessage.innerText = "Something Went Wrong";
        setInterval(() => {
          errorMessage.classList.add("hidden");
        }, 1000);
      }
    } catch (error) {
      console.error("Error:", error);
      alert("An error occurred during registration");
      setInterval(() => {
        errorMessage.classList.add("hidden");
      }, 1000);
    }
  });
}
async function handleSignIn() {
  const form = document.querySelector("#signInForm");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const formData = {
      email: form.email.value.trim(),
      password: form.password.value.trim(),
    };

    // Get or create error message element
    let errorDiv = document.getElementById("js-error-message");
    if (!errorDiv) {
      errorDiv = document.createElement("div");
      errorDiv.id = "js-error-message";
      errorDiv.className = "mb-6 p-4 bg-red-50 border border-red-200 rounded-xl hidden";
      errorDiv.innerHTML = `
        <div class="flex items-center gap-2">
          <svg class="w-5 h-5 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <p class="text-sm font-semibold text-red-800 js-error-text"></p>
        </div>
      `;
      form.parentElement.insertBefore(errorDiv, form);
    }

    const errorText = errorDiv.querySelector(".js-error-text");

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Requested-With": "XMLHttpRequest"
        },
        body: JSON.stringify(formData),
      });

      if (response.ok || response.status === 303) {
        // Redirect to /assistant after login
        window.location.href = "/assistant";
      } else {
        const errorData = await response.json();
        errorText.textContent = errorData.detail || "An error occurred. Please try again.";
        errorDiv.classList.remove("hidden");
      }
    } catch (error) {
      console.error("Login error:", error);
      errorText.textContent = "An error occurred. Please try again.";
      errorDiv.classList.remove("hidden");
    }
  });
}

// Initialize when DOM loads
document.addEventListener("DOMContentLoaded", () => {
  handleSignIn();
});

// Add this to your existing modal functions
function closeSignUpModal() {
  document.getElementById("signUpModal").classList.add("hidden");
}

// Initialize when DOM loads
document.addEventListener("DOMContentLoaded", handleSignUp);

// contact us
const contactForm = document.querySelector(".contact_form");
if (contactForm) {
  contactForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const form = e.target;
    const submitButton = form.querySelector('button[type="submit"]');
    const originalButtonText = submitButton.innerHTML;

    // Get message elements (may not exist on all pages)
    const successMsg = document.getElementById("success-message");
    const errorMsg = document.getElementById("error-message");

    // Clear previous messages
    if (successMsg) successMsg.classList.add("hidden");
    if (errorMsg) errorMsg.classList.add("hidden");

    try {
      // Show loading state
      submitButton.innerHTML = `
            <div class="flex items-center justify-center gap-2">
                <svg class="animate-spin h-5 w-5 text-black" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                    <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Sending...
            </div>
        `;
      submitButton.disabled = true;

      // Get form data using correct field names
      const formData = {
        email: form.elements.email.value,
        subject: form.elements.subject.value,
        message: form.elements.message.value,
      };

      const response = await fetch("/api/contact-us", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(formData),
      });

      const responseData = await response.json();

      if (!response.ok) {
        throw new Error(responseData.detail || "Failed to send message");
      }

      // On success
      form.reset();
      if (successMsg) {
        successMsg.classList.remove("hidden");
        successMsg.innerText = "Message sent successfully!";

        // Hide success message after 5 seconds
        setTimeout(() => {
          successMsg.classList.add("hidden");
        }, 5000);
      }
    } catch (error) {
      console.error("Error:", error);
      if (errorMsg) {
        errorMsg.classList.remove("hidden");
        errorMsg.innerText = error.message;

        // Hide error message after 5 seconds
        setTimeout(() => {
          errorMsg.classList.add("hidden");
        }, 5000);
      }
    } finally {
      submitButton.innerHTML = originalButtonText;
      submitButton.disabled = false;
    }
  });
}