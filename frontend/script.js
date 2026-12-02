// The backend (FastAPI) serves this website and the API on the same address,
// so every request below is a plain relative fetch() and the login cookie is sent automatically.
// Open the site through the backend, for example http://localhost:8000, not by double clicking the HTML files.
//
// API reference: docs/API.md


// Talking to the backend

// Sends a request to /api/... and returns the parsed JSON (or null when there is no body).
// If the backend answers with an error, this throws an Error whose message is the text from the
// backend ("Email or password is incorrect.") and whose .status is the HTTP status code.
async function apiRequest(method, path, body) {
  let response;

  try {
    response = await fetch("/api" + path, {
      method: method,
      headers: body ? { "Content-Type": "application/json" } : {},
      credentials: "same-origin",
      body: body ? JSON.stringify(body) : undefined
    });
  } catch (networkError) {
    throw new Error("Can't reach the server. Check your connection and try again.");
  }

  if (response.status === 204) {
    return null;
  }

  let data = null;

  try {
    data = await response.json();
  } catch (parseError) {
    // The body was not JSON, so the generic message below is used
  }

if (!response.ok) {
    let errorMessage = "Something went wrong. Try again.";

    if (data && typeof data.detail === "string") {
      errorMessage = data.detail;
    } else if (data && Array.isArray(data.detail) && data.detail.length > 0) {
      errorMessage = data.detail[0].msg || errorMessage;
    }

    const error = new Error(errorMessage);
    error.status = response.status;
    throw error;
  }

  return data;
}

function showFormMessage(messageText) {
  document.getElementById("formMessage").textContent = messageText;
}

// Disables the button and shows a loading text while a request runs.
// If the request fails, it shows the error message and turns the button back on.
// Used by the log in, sign up, and questionnaire forms.
async function runWithLoadingState(submitButton, loadingText, sendRequest) {
  const originalButtonText = submitButton.textContent;

  submitButton.disabled = true;
  submitButton.textContent = loadingText;
  showFormMessage("");

  try {
    await sendRequest();
  } catch (error) {
    showFormMessage(error.message || "Something went wrong. Try again.");
    submitButton.disabled = false;
    submitButton.textContent = originalButtonText;
  }
}


// The logged in user comes from the backend now (GET /api/auth/me), not from localStorage.
// Returns { id, name, email }, or null when nobody is logged in.
async function loadCurrentUser() {
  try {
    const data = await apiRequest("GET", "/auth/me");
    return data.user;
  } catch (error) {
    if (error.status === 401) {
      return null;
    }
    throw error;
  }
}


// Log in page

function setUpLoginPage() {
  const loginForm = document.getElementById("loginForm");

  if (!loginForm) {
    return;
  }

  loginForm.addEventListener("submit", function (event) {
    event.preventDefault();

    const submitButton = loginForm.querySelector("button[type=submit]");

    runWithLoadingState(submitButton, "Logging in…", async function () {
      // The backend checks the password and throws an error if it is wrong
      await apiRequest("POST", "/auth/login", {
        email: loginForm.email.value.trim(),
        password: loginForm.password.value
      });

      window.location.href = "home.html";
    });
  });
}


// Sign up page

function setUpSignupPage() {
  const signupForm = document.getElementById("signupForm");

  if (!signupForm) {
    return;
  }

  signupForm.addEventListener("submit", function (event) {
    event.preventDefault();

    if (signupForm.password.value !== signupForm.confirmPassword.value) {
      showFormMessage("Those two passwords don't match. Check them and try again.");
      return;
    }

    const submitButton = signupForm.querySelector("button[type=submit]");

    runWithLoadingState(submitButton, "Creating your account…", async function () {
      // Creating the account also logs the user in
      await apiRequest("POST", "/auth/signup", {
        fullName: signupForm.fullName.value.trim(),
        email: signupForm.email.value.trim(),
        password: signupForm.password.value
      });

      window.location.href = "home.html";
    });
  });
}

// Google button (log in and sign up pages)

function setUpGoogleButton() {
  const googleButton = document.getElementById("googleButton");

  if (googleButton) {
    googleButton.addEventListener("click", function () {
      showFormMessage("Google sign in isn't connected yet. Use your email for now.");
    });
  }
}


// Navbar and greetings (home, questionnaire, dashboard, history)

function setUpNavbarAndGreetings(currentUser) {
  const firstName = currentUser ? currentUser.name.split(" ")[0] : "friend";

  document.querySelectorAll(".userNameText").forEach(function (nameElement) {
    nameElement.textContent = firstName;
  });

  const userInitial = document.getElementById("userInitial");

  if (userInitial) {
    userInitial.textContent = currentUser ? firstName.charAt(0).toUpperCase() : "?";
  }

  const logoutButton = document.getElementById("logoutButton");

  if (logoutButton) {
    logoutButton.addEventListener("click", async function () {
      try {
        await apiRequest("POST", "/auth/logout");
      } finally {
        window.location.href = "login.html";
      }
    });
  }

  const currentHour = new Date().getHours();
  let timeGreeting = "Good evening";

  if (currentHour < 5) {
    timeGreeting = "Still up";
  } else if (currentHour < 12) {
    timeGreeting = "Good morning";
  } else if (currentHour < 18) {
    timeGreeting = "Good afternoon";
  }

  document.querySelectorAll(".timeGreeting").forEach(function (greetingElement) {
    greetingElement.textContent = timeGreeting;
  });
}


// Questionnaire page

function setUpQuestionnairePage() {
  const questionnaireForm = document.getElementById("questionnaireForm");

  if (!questionnaireForm) {
    return;
  }

  const questionItems = questionnaireForm.querySelectorAll(".questionItem");
  const totalQuestions = questionItems.length;
  const progressText = document.getElementById("progressText");
  const progressMessage = document.getElementById("progressMessage");
  const progressFill = document.getElementById("progressFill");

  // Runs every time the user answers something: marks answered questions and updates the progress area
  questionnaireForm.addEventListener("input", function () {
    let answeredCount = 0;

    questionItems.forEach(function (questionItem) {
      let isAnswered;

      if (questionItem.querySelector("input[type=radio]")) {
      
        isAnswered = questionItem.querySelector("input[type=radio]:checked") !== null;
      } else {
        
        const answerFields = questionItem.querySelectorAll("input, select");

        isAnswered = Array.from(answerFields).every(function (answerField) {
          return answerField.value.trim() !== "";
        });
      }

      questionItem.classList.toggle("answered", isAnswered);

      if (isAnswered) {
        answeredCount++;
      }
    });

    let encouragement = "Start whenever you're ready.";

    if (answeredCount === totalQuestions) {
      encouragement = "That's all of them. Ready when you are.";
    } else if (answeredCount === totalQuestions - 1) {
      encouragement = "Just one left.";
    } else if (answeredCount >= totalQuestions / 2) {
      encouragement = "Halfway there.";
    } else if (answeredCount > 0) {
      encouragement = "Good start.";
    }

    progressText.textContent = answeredCount + " of " + totalQuestions + " answered";
    progressMessage.textContent = encouragement;
    progressFill.style.width = (answeredCount / totalQuestions) * 100 + "%";
  });

  questionnaireForm.addEventListener("submit", function (event) {
    event.preventDefault();

    
    const questionnaireAnswers = Object.fromEntries(new FormData(questionnaireForm));

    for (const fieldName in questionnaireAnswers) {
      questionnaireAnswers[fieldName] = Number(questionnaireAnswers[fieldName]);
    }

    const heightInMeters = questionnaireAnswers.heightCm / 100;
    const bodyMassIndex = questionnaireAnswers.weightKg / (heightInMeters * heightInMeters);

    if (bodyMassIndex < 12 || bodyMassIndex > 98) {
      showFormMessage("That height and weight give a BMI outside the range we can handle. Check them and try again.");
      return;
    }

    questionnaireAnswers.BMI = Math.round(bodyMassIndex * 10) / 10;
    delete questionnaireAnswers.heightCm;
    delete questionnaireAnswers.weightKg;

    const submitButton = questionnaireForm.querySelector("button[type=submit]");

    runWithLoadingState(submitButton, "Calculating your result…", async function () {
      // The backend runs the model, saves the result to this user's history and sends it back.
      // The dashboard loads the saved result itself, so there is nothing to keep in the browser.
      await apiRequest("POST", "/predictions", questionnaireAnswers);

      window.location.href = "dashboard.html";
    });
  });
}


// Home page: "Your last result"

function formatFullDateTime(isoString) {
  const parsedDate = new Date(isoString);
  const datePart = parsedDate.toLocaleDateString("en", {
    month: "long",
    day: "numeric",
    year: "numeric"
  });
  const timePart = parsedDate.toLocaleTimeString("en", {
    hour: "numeric",
    minute: "2-digit"
  });

  return datePart + " at " + timePart;
}

function formatShortDate(isoString) {
  return new Date(isoString).toLocaleDateString("en", {
    month: "short",
    day: "numeric"
  });
}

function isHighRiskLevel(riskLevel) {
  return riskLevel === "High" || riskLevel === "Very high";
}

async function setUpHomePage() {
  const emptyBox = document.getElementById("homeLastResultEmpty");
  const resultCard = document.getElementById("homeLastResultCard");

  if (!emptyBox || !resultCard) {
    return;
  }

  try {
    const historyData = await apiRequest("GET", "/predictions?limit=1");

    if (!historyData.items || historyData.items.length === 0) {
      return;
    }

    const latestItem = historyData.items[0];
    const fullLatest = await apiRequest("GET", "/predictions/" + latestItem.id);

    document.getElementById("homeLastResultDate").textContent = "Checked on " + formatFullDateTime(fullLatest.createdAt);
    document.getElementById("homeLastResultTitle").textContent = fullLatest.riskLevel + " risk (" + fullLatest.riskScore.toFixed(1) + "%)";
    document.getElementById("homeLastResultMeaning").textContent = fullLatest.meaning;

    const badge = document.getElementById("homeLastResultBadge");
    badge.textContent = "Confidence " + fullLatest.confidence.toFixed(1) + "%";
    badge.className = isHighRiskLevel(fullLatest.riskLevel) ? "tag tagCoral" : "tag";

    emptyBox.classList.add("hidden");
    resultCard.classList.remove("hidden");
  } catch (error) {
    // Keep the default "Nothing here yet." block if no result is available
  }
}


// Dashboard page

function showRows(listElement, rows) {
  listElement.innerHTML = "";

  rows.forEach(function (row) {
    const listItem = document.createElement("li");
    listItem.className = "listRow";

    const labelText = document.createElement("span");
    labelText.textContent = row.label;

    const rightText = document.createElement("strong");
    rightText.textContent = row.value;

    listItem.append(labelText, rightText);
    listElement.appendChild(listItem);
  });
}

function renderRiskScale(riskLevels, activeRiskLevel) {
  const levelScale = document.getElementById("levelScale");

  if (!levelScale || !Array.isArray(riskLevels) || riskLevels.length === 0) {
    return;
  }

  levelScale.innerHTML = "";

  riskLevels.forEach(function (band, index) {
    const chip = document.createElement("div");
    chip.className = "levelChip";

    if (band.name === activeRiskLevel) {
      chip.classList.add("active");
    }

    const nameText = document.createElement("span");
    nameText.textContent = band.name;

    const rangeText = document.createElement("small");
    rangeText.className = "levelChipRange";

    if (index === 0 && riskLevels.length > 1) {
      rangeText.textContent = "Under " + riskLevels[1].minScore + "%";
    } else if (index < riskLevels.length - 1) {
      rangeText.textContent = band.minScore + "% to " + (riskLevels[index + 1].minScore - 1) + "%";
    } else {
      rangeText.textContent = band.minScore + "% and up";
    }

    chip.append(nameText, rangeText);
    levelScale.appendChild(chip);
  });
}

function renderDivergingFactorChart(chartContainer, factorItems, showHabitType) {
  if (!chartContainer) {
    return;
  }

  chartContainer.innerHTML = "";

  if (factorItems.length === 0) {
    const emptyNote = document.createElement("p");
    emptyNote.className = "mutedText";
    emptyNote.textContent = "Nothing stands out in your answers.";
    chartContainer.appendChild(emptyNote);
    return;
  }

  let largestImpact = 1;

  factorItems.forEach(function (factorItem) {
    const absoluteImpact = Math.abs(factorItem.impact);
    if (absoluteImpact > largestImpact) {
      largestImpact = absoluteImpact;
    }
  });

  factorItems.forEach(function (factorItem) {
    const row = document.createElement("div");
    row.className = "divergingRow";

    const rowHeader = document.createElement("div");
    rowHeader.className = "divergingRowHeader";

    const titleText = document.createElement("span");
    titleText.textContent = factorItem.label + ": " + factorItem.valueText;

    if (showHabitType) {
      const kindLabel = document.createElement("small");
      kindLabel.className = "mutedText";
      kindLabel.textContent = factorItem.modifiable ? " (Habit)" : " (Background)";
      titleText.appendChild(kindLabel);
    }

    const impactTag = document.createElement("span");
    const formattedPoints = Math.abs(factorItem.impact).toFixed(1);

    if (factorItem.impact > 0) {
      impactTag.className = "tag tagCoral";
      impactTag.textContent = "+" + formattedPoints + " pts";
    } else if (factorItem.impact < 0) {
      impactTag.className = "tag";
      impactTag.textContent = formattedPoints + " pts lower";
    } else {
      impactTag.className = "tag tagNeutral";
      impactTag.textContent = "0.0 pts";
    }

    rowHeader.append(titleText, impactTag);

    const track = document.createElement("div");
    track.className = "divergingTrack";

    const leftHalf = document.createElement("div");
    leftHalf.className = "divergingLeftHalf";

    const rightHalf = document.createElement("div");
    rightHalf.className = "divergingRightHalf";

    const barWidthPercent = Math.max(8, Math.round((Math.abs(factorItem.impact) / largestImpact) * 100));

    if (factorItem.impact < 0) {
      const leftFill = document.createElement("div");
      leftFill.className = "divergingFillLeft";
      leftFill.style.width = barWidthPercent + "%";
      leftHalf.appendChild(leftFill);
    } else if (factorItem.impact > 0) {
      const rightFill = document.createElement("div");
      rightFill.className = "divergingFillRight";
      rightFill.style.width = barWidthPercent + "%";
      rightHalf.appendChild(rightFill);
    }

    track.append(leftHalf, rightHalf);
    row.append(rowHeader, track);
    chartContainer.appendChild(row);
  });
}

function createSvgNode(tagName, attributes) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tagName);

  for (const attributeName in attributes) {
    element.setAttribute(attributeName, attributes[attributeName]);
  }

  return element;
}

function renderTrendChart(trendList, totalChecks) {
  const trendCard = document.getElementById("trendCard");
  const totalChecksText = document.getElementById("totalChecksText");
  const trendSingleNote = document.getElementById("trendSingleNote");
  const trendChartWrap = document.getElementById("trendChartWrap");
  const trendChart = document.getElementById("trendChart");

  if (!trendCard || !Array.isArray(trendList) || trendList.length === 0) {
    return;
  }

  trendCard.classList.remove("hidden");

  if (totalChecksText) {
    totalChecksText.textContent = totalChecks + (totalChecks === 1 ? " check saved" : " checks saved");
  }

  if (trendList.length < 2) {
    trendSingleNote.classList.remove("hidden");
    trendChartWrap.classList.add("hidden");
    return;
  }

  trendSingleNote.classList.add("hidden");
  trendChartWrap.classList.remove("hidden");
  trendChart.innerHTML = "";

  const leftPad = 44;
  const rightPad = 24;
  const topPad = 26;
  const bottomPad = 36;
  const plotWidth = 640 - leftPad - rightPad;
  const plotHeight = 210 - topPad - bottomPad;

  [0, 25, 50, 75, 100].forEach(function (gridScore) {
    const lineY = topPad + plotHeight - (gridScore / 100) * plotHeight;

    trendChart.appendChild(createSvgNode("line", {
      x1: leftPad,
      y1: lineY,
      x2: leftPad + plotWidth,
      y2: lineY,
      class: "chartGridLine"
    }));

    if (gridScore === 0 || gridScore === 50 || gridScore === 100) {
      const axisLabel = createSvgNode("text", {
        x: leftPad - 8,
        y: lineY + 4,
        "text-anchor": "end",
        class: "chartAxisLabel"
      });
      axisLabel.textContent = gridScore + "%";
      trendChart.appendChild(axisLabel);
    }
  });

  const plottedPoints = trendList.map(function (entry, index) {
    const pointX = leftPad + (index / (trendList.length - 1)) * plotWidth;
    const clampedScore = Math.max(0, Math.min(100, entry.riskScore));
    const pointY = topPad + plotHeight - (clampedScore / 100) * plotHeight;

    return {
      pointX: pointX,
      pointY: pointY,
      score: entry.riskScore,
      dateLabel: formatShortDate(entry.createdAt)
    };
  });

  const polylinePoints = plottedPoints.map(function (point) {
    return point.pointX.toFixed(1) + "," + point.pointY.toFixed(1);
  }).join(" ");

  trendChart.appendChild(createSvgNode("polyline", {
    points: polylinePoints,
    class: "chartLine"
  }));

  plottedPoints.forEach(function (point, index) {
    const isLatestPoint = index === plottedPoints.length - 1;

    trendChart.appendChild(createSvgNode("circle", {
      cx: point.pointX.toFixed(1),
      cy: point.pointY.toFixed(1),
      r: isLatestPoint ? "6" : "4.5",
      class: isLatestPoint ? "chartDotLatest" : "chartDot"
    }));

    const scoreText = createSvgNode("text", {
      x: point.pointX.toFixed(1),
      y: (point.pointY - 10).toFixed(1),
      "text-anchor": "middle",
      class: "chartValueLabel"
    });
    scoreText.textContent = Math.round(point.score) + "%";
    trendChart.appendChild(scoreText);

    const dateText = createSvgNode("text", {
      x: point.pointX.toFixed(1),
      y: 210 - 10,
      "text-anchor": "middle",
      class: "chartAxisLabel"
    });
    dateText.textContent = point.dateLabel;
    trendChart.appendChild(dateText);
  });
}

function renderDashboardResult(resultData, isPastResult) {
  const todayLabel = document.getElementById("todayLabel");

  if (resultData.createdAt) {
    const labelPrefix = isPastResult ? "Past result from " : "Checked on ";
    todayLabel.textContent = labelPrefix + formatFullDateTime(resultData.createdAt);
  }

  document.getElementById("riskLevelValue").textContent = resultData.riskLevel;
  document.getElementById("riskMeaningText").textContent = resultData.meaning;
  document.getElementById("riskScoreValue").textContent = resultData.riskScore.toFixed(1) + "%";
  document.getElementById("confidenceValue").textContent = resultData.confidence.toFixed(1) + "%";

  renderRiskScale(resultData.riskLevels, resultData.riskLevel);

  const recommendationList = document.getElementById("recommendationList");
  recommendationList.innerHTML = "";

  resultData.recommendations.forEach(function (recommendation) {
    const listItem = document.createElement("li");
    listItem.textContent = recommendation.title + " ";

    const reasonText = document.createElement("span");
    reasonText.textContent = recommendation.reason;

    listItem.appendChild(reasonText);
    recommendationList.appendChild(listItem);
  });

  const topFactors = resultData.factorsRaising.concat(resultData.factorsLowering);
  renderDivergingFactorChart(document.getElementById("factorChart"), topFactors, false);

  const allFactorChart = document.getElementById("allFactorChart");
  if (allFactorChart && Array.isArray(resultData.allFactors)) {
    renderDivergingFactorChart(allFactorChart, resultData.allFactors, true);
    document.getElementById("allFactorsBox").classList.remove("hidden");
  }

  const answerList = document.getElementById("answerList");
  if (answerList && Array.isArray(resultData.answersReadable)) {
    showRows(answerList, resultData.answersReadable.map(function (answer) {
      return {
        label: answer.label,
        value: answer.valueText
      };
    }));
    document.getElementById("answersBox").classList.remove("hidden");
  }

  document.getElementById("dashboardDetailsGrid").classList.remove("hidden");
}

async function setUpDashboardPage() {
  const todayLabel = document.getElementById("todayLabel");

  if (!todayLabel) {
    return;
  }

  todayLabel.textContent = new Date().toLocaleDateString("en", {
    weekday: "long",
    month: "long",
    day: "numeric"
  });

  const riskLevelValue = document.getElementById("riskLevelValue");
  const riskMeaningText = document.getElementById("riskMeaningText");
  const searchParams = new URLSearchParams(window.location.search);
  const selectedPredictionId = searchParams.get("id");

  if (selectedPredictionId) {
    try {
      const pastResult = await apiRequest("GET", "/predictions/" + encodeURIComponent(selectedPredictionId));
      renderDashboardResult(pastResult, true);
      document.getElementById("latestResultButton").classList.remove("hidden");
      document.getElementById("allHistoryLink").classList.remove("hidden");
    } catch (error) {
      riskLevelValue.textContent = "Not found";
      riskMeaningText.textContent = error.message || "Could not load that past result.";
      document.getElementById("latestResultButton").classList.remove("hidden");
      document.getElementById("allHistoryLink").classList.remove("hidden");
    }
    return;
  }

  let dashboardData;

  try {
    dashboardData = await apiRequest("GET", "/dashboard");
  } catch (error) {
    riskLevelValue.textContent = "Unavailable";
    riskMeaningText.textContent = error.message || "Could not load your dashboard right now.";
    return;
  }

  if (!dashboardData.hasResult || !dashboardData.latest) {
    riskLevelValue.textContent = "No result yet";
    riskMeaningText.textContent = "Take the questionnaire to see your result here.";
    return;
  }

  if (dashboardData.changeSincePrevious !== null && dashboardData.changeSincePrevious !== undefined) {
    const changeStatBox = document.getElementById("changeStatBox");
    const changeValue = document.getElementById("changeValue");
    const changePoints = Math.abs(dashboardData.changeSincePrevious).toFixed(1);

    if (dashboardData.changeSincePrevious < 0) {
      changeValue.textContent = changePoints + " pts lower";
    } else if (dashboardData.changeSincePrevious > 0) {
      changeValue.textContent = changePoints + " pts higher";
    } else {
      changeValue.textContent = "No change";
    }

    changeStatBox.classList.remove("hidden");
  }

  renderDashboardResult(dashboardData.latest, false);
  renderTrendChart(dashboardData.trend, dashboardData.total);
}


// History page

async function setUpHistoryPage() {
  const historyList = document.getElementById("historyList");
  const emptyState = document.getElementById("historyEmptyState");
  const countText = document.getElementById("historyCountText");

  if (!historyList || !emptyState) {
    return;
  }

  try {
    const historyData = await apiRequest("GET", "/predictions?limit=50");

    if (!historyData.items || historyData.items.length === 0) {
      return;
    }

    if (countText) {
      countText.textContent = historyData.total + (historyData.total === 1 ? " result saved" : " results saved");
    }

    historyList.innerHTML = "";

    historyData.items.forEach(function (historyItem) {
      const card = document.createElement("article");
      card.className = "card historyCard";

      const infoColumn = document.createElement("div");

      const dateTitle = document.createElement("h3");
      dateTitle.textContent = formatFullDateTime(historyItem.createdAt);

      const summaryLine = document.createElement("p");
      summaryLine.className = "mutedText";
      summaryLine.textContent = "Risk score: " + historyItem.riskScore.toFixed(1) + "% · Confidence: " + historyItem.confidence.toFixed(1) + "%";

      infoColumn.append(dateTitle, summaryLine);

      const actionColumn = document.createElement("div");
      actionColumn.className = "buttonRow";

      const riskTag = document.createElement("span");
      riskTag.className = isHighRiskLevel(historyItem.riskLevel) ? "tag tagCoral" : "tag";
      riskTag.textContent = historyItem.riskLevel;

      const viewLink = document.createElement("a");
      viewLink.className = "button buttonOutline";
      viewLink.href = "dashboard.html?id=" + historyItem.id;
      viewLink.textContent = "View result";

      actionColumn.append(riskTag, viewLink);
      card.append(infoColumn, actionColumn);
      historyList.appendChild(card);
    });

    emptyState.classList.add("hidden");
    historyList.classList.remove("hidden");
  } catch (error) {
    emptyState.querySelector("h2").textContent = "Could not load your history.";
    emptyState.querySelector("p").textContent = error.message || "Please try refreshing the page.";
  }
}


// Start the page: find out who is logged in, then set up the parts this page has

async function startPage() {
  let currentUser = null;

  try {
    currentUser = await loadCurrentUser();
  } catch (error) {
    // The server can't be reached. Pages that need a login can't work, so they go to the log in page.
    console.error(error);
  }

  const isProtectedPage = document.body.classList.contains("protectedPage");
  const isAuthPage = document.getElementById("loginForm") || document.getElementById("signupForm");

  if (isProtectedPage && !currentUser) {
    window.location.replace("login.html");
    return;
  }

  if (isAuthPage && currentUser) {
    // Already logged in, so skip the log in and sign up pages
    window.location.replace("home.html");
    return;
  }
  document.body.classList.add("ready");

  setUpLoginPage();
  setUpSignupPage();
  setUpGoogleButton();
  setUpNavbarAndGreetings(currentUser);
  setUpQuestionnairePage();
  setUpHomePage();
  setUpDashboardPage();
  setUpHistoryPage();
}

startPage();
