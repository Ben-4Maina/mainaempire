(() => {
  "use strict";
  const root = document.getElementById("vanman-sales-bot");
  if (!root) return;
  const panel = root.querySelector(".vbot-panel");
  const toggle = root.querySelector(".vbot-toggle");
  const close = root.querySelector(".vbot-close");
  const log = root.querySelector(".vbot-log");
  const form = root.querySelector(".vbot-form");
  const input = root.querySelector(".vbot-input");
  const registerUrl = root.dataset.registerUrl || "/portal/register";
  const contact = root.dataset.contact || "vanmanltd052@gmail.com";
  const plans = [
    ["Starter", "KSh 1,000/month", "A simple business workspace, customer and enquiry records, storefront and activity tracking."],
    ["Growth", "KSh 2,500/month", "Starter features plus product and service catalogue, bookings, support and follow-up workflows."],
    ["Professional", "KSh 5,000/month", "Growth features plus expanded reporting and scoped team/workflow needs."],
    ["Enterprise", "Custom quotation", "Custom workspace, integration and access planning for larger organisations."]
  ];
  const services = [
    "Business OS and workflow organisation",
    "AI-assisted business automation",
    "Marketing and customer acquisition support",
    "Digital products, documents and business support",
    "Custom enterprise software and integrations"
  ];
  function addMessage(text, who) {
    const item = document.createElement("div");
    item.className = "vbot-message " + (who === "user" ? "is-user" : "is-bot");
    item.textContent = text;
    log.appendChild(item);
    log.scrollTop = log.scrollHeight;
  }
  function addActions(actions) {
    const wrap = document.createElement("div");
    wrap.className = "vbot-actions";
    actions.forEach(action => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "vbot-chip";
      button.textContent = action.label;
      button.addEventListener("click", () => respond(action.value));
      wrap.appendChild(button);
    });
    log.appendChild(wrap);
    log.scrollTop = log.scrollHeight;
  }
  function showPlans() {
    addMessage(plans.map(p => p[0] + " — " + p[1] + ": " + p[2]).join("\n\n"), "bot");
    addMessage("These are displayed enquiry prices. Vanman confirms availability, billing method and activation before a subscription starts.", "bot");
    addActions([{label:"Create an account",value:"account"},{label:"Ask for a quotation",value:"quote"}]);
  }
  function respond(raw) {
    const value = String(raw || "").trim();
    if (!value) return;
    addMessage(value, "user");
    const q = value.toLowerCase();
    if (q === "plans" || /price|pricing|package|subscription|plan/.test(q)) {
      showPlans();
    } else if (q === "services" || /service|what can you do|offer/.test(q)) {
      addMessage("Vanman can help with:\n• " + services.join("\n• ") + "\n\nTell us which outcome you need and we’ll guide you to the right next step.", "bot");
      addActions([{label:"Business OS plans",value:"plans"},{label:"Request a quotation",value:"quote"}]);
    } else if (q === "account" || /sign up|register|create account|start/.test(q)) {
      addMessage("You can create a customer account to submit a service request and follow its progress. Use the secure registration page below.", "bot");
      addActions([{label:"Create customer account",value:"open-register"},{label:"See services",value:"services"}]);
    } else if (q === "quote" || /quote|quotation|talk to|human|contact|buy|purchase/.test(q)) {
      addMessage("For a tailored quotation, email Vanman with your business name, the problem you want solved and your preferred contact method. Please do not send passwords or payment PINs.", "bot");
      addActions([{label:"Email Vanman",value:"email"},{label:"Create account",value:"account"}]);
    } else if (q === "open-register") {
      window.location.href = registerUrl;
      return;
    } else if (q === "email") {
      window.location.href = "mailto:" + encodeURIComponent(contact) + "?subject=" + encodeURIComponent("Vanman SaaS enquiry");
      return;
    } else if (/hello|hi|hey|habari/.test(q)) {
      addMessage("Hello! I’m Vanman’s automated sales assistant. I can explain our services, Business OS plans and how to request a quotation.", "bot");
      addActions([{label:"Explore services",value:"services"},{label:"View plans and prices",value:"plans"},{label:"Talk to the team",value:"quote"}]);
    } else {
      addMessage("Thanks for explaining. I can help with Vanman services, Business OS plans or a quotation. For a detailed assessment, our team will need to review your requirements.", "bot");
      addActions([{label:"Explore services",value:"services"},{label:"View plans",value:"plans"},{label:"Request human follow-up",value:"quote"}]);
    }
  }
  toggle.addEventListener("click", () => {
    const open = panel.hidden;
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    if (open) input.focus();
  });
  close.addEventListener("click", () => {
    panel.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
    toggle.focus();
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    const value = input.value.trim();
    if (!value) return;
    input.value = "";
    respond(value);
  });
  root.querySelectorAll("[data-vbot-choice]").forEach(button => {
    button.addEventListener("click", () => respond(button.dataset.vbotChoice));
  });
  addMessage("Welcome to Vanman. I can help you find a business solution, compare our workspace plans or request a quotation. What would you like to do?", "bot");
  addActions([{label:"Explore services",value:"services"},{label:"View plans and prices",value:"plans"},{label:"Talk to Vanman",value:"quote"}]);
})();