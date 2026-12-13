(() => {
  const init = window.__INITIAL_STATE__ || {};
  const CHALLENGE_WORDS = init.challengeWords || [
    "CHAOS",
    "FINGER",
    "PYTHON",
    "SCRAMBLE",
    "HACKATHON",
    "POINT",
    "TRACK",
  ];
  const QWERTY_LETTERS = init.qwertyLetters || "QWERTYUIOPASDFGHJKLZXCVBNM".split("");
  const CONFIG = Object.assign(
    {
      chaos_enabled: true,
      finger_margin_x: 0.12,
      finger_margin_y: 0.12,
      finger_smoothing: 0.45,
      finger_deadzone_px: 3,
      finger_dwell_frames: 12,
      finger_dwell_radius_px: 28,
      finger_cooldown_frames: 12,
      click_indicator_frames: 8,
    },
    init.config || {}
  );

  const ROW_SIZES = [10, 9, 7];

  const state = {
    wordIndex: 0,
    targetWord: CHALLENGE_WORDS[0],
    typedText: "",
    clickCount: 0,
    scrambledClicks: 0,
    wordsCompleted: 0,
    wordAwarded: false,
    chaosEnabled: Boolean(CONFIG.chaos_enabled),
    keyOrder: [...QWERTY_LETTERS],
    letterButtons: [],
    fingerActive: false,
    stream: null,
    rafId: null,
    lastFrameMs: 0,
    focusPos: null,
    dwellAnchor: null,
    holdFrames: 0,
    cooldownLeft: 0,
    clickFlashLeft: 0,
    hoveredEl: null,
    mpHands: null,
    mpBusy: false,
    mpDetection: { detected: false, tipX: 0, tipY: 0, box: null, pinching: false },
    wasPinching: false,
    wordStartMs: null,
    timerIntervalId: null,
    autoNextTimeoutId: null,
    skinBounds: {
      yMin: 45,
      crMin: 133,
      crMax: 173,
      cbMin: 77,
      cbMax: 127,
      hMax: 25,
      sMin: 30,
      sMax: 225,
      vMin: 50,
    },
  };

  // DOM references
  const rowEls = [
    document.getElementById("row-0"),
    document.getElementById("row-1"),
    document.getElementById("row-2"),
  ];
  const spaceBtn = document.getElementById("space-btn");
  const backspaceBtn = document.getElementById("backspace-btn");
  const chaosToggle = document.getElementById("chaos-toggle");
  const chaosToggleText = document.getElementById("chaos-toggle-text");
  const autoNextToggle = document.getElementById("auto-next-toggle");
  const soundToggle = document.getElementById("sound-toggle");
  const fingerBtn = document.getElementById("finger-btn");
  const clearBtn = document.getElementById("clear-btn");
  const nextWordBtn = document.getElementById("next-word-btn");
  const fullscreenBtn = document.getElementById("fullscreen-btn");
  const statsLabel = document.getElementById("stats-label");
  const challengeLabel = document.getElementById("challenge-label");
  const timerLabel = document.getElementById("timer-label");
  const typedLabel = document.getElementById("typed-label");
  const statusLabel = document.getElementById("status-label");

  const indicatorBadge = document.getElementById("indicator-badge");
  const indicatorLed = document.getElementById("indicator-led");
  const indicatorBarFill = document.getElementById("indicator-bar-fill");

  const webcamVideo = document.getElementById("webcam-video");
  const cameraCanvas = document.getElementById("camera-canvas");
  const cameraCtx = cameraCanvas.getContext("2d");
  const cameraPlaceholder = document.getElementById("camera-placeholder");
  const trackerModeSelect = document.getElementById("tracker-mode");
  const maskFaceToggle = document.getElementById("mask-face-toggle");
  const dwellSlider = document.getElementById("dwell-slider");
  const dwellVal = document.getElementById("dwell-val");
  const smoothSlider = document.getElementById("smooth-slider");
  const smoothVal = document.getElementById("smooth-val");
  const resetCalBtn = document.getElementById("reset-cal-btn");
  const calHint = document.getElementById("cal-hint");

  const cameraCoordsEl = document.getElementById("camera-coords");
  const focusCoordsEl = document.getElementById("focus-coords");
  const hoverCoordsEl = document.getElementById("hover-coords");
  const radarCanvas = document.getElementById("radar-canvas");
  const radarCtx = radarCanvas.getContext("2d");

  const fingerCursor = document.getElementById("finger-cursor");
  const cursorRingProgress = document.getElementById("cursor-ring-progress");
  const RING_CIRCUMFERENCE = 2 * Math.PI * 18;

  // Offscreen processing canvas (fast 160x120 skin/pointer segmentation)
  const PROC_W = 160;
  const PROC_H = 120;
  const procCanvas = document.createElement("canvas");
  procCanvas.width = PROC_W;
  procCanvas.height = PROC_H;
  const procCtx = procCanvas.getContext("2d", { willReadFrequently: true });

  // ---- Web Audio API sound effects (zero dependencies) ----
  let audioCtx = null;

  function playTone(freq, durationSec, type = "sine", gainVal = 0.08) {
    if (!soundToggle || !soundToggle.checked) return;
    const AudioCtor = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtor) return;
    if (!audioCtx) {
      audioCtx = new AudioCtor();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
    gain.gain.setValueAtTime(gainVal, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + durationSec);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + durationSec);
  }

  function playWinFanfare() {
    playTone(523.25, 0.12, "triangle", 0.1);
    setTimeout(() => playTone(659.25, 0.12, "triangle", 0.1), 90);
    setTimeout(() => playTone(783.99, 0.22, "triangle", 0.11), 180);
  }

  // ---- Timer & localStorage best-time tracking ----
  function getBestTime(word) {
    try {
      const raw = localStorage.getItem(`gk_best_${word}`);
      return raw ? parseFloat(raw) : null;
    } catch (_e) {
      return null;
    }
  }

  function saveBestTime(word, seconds) {
    try {
      const prev = getBestTime(word);
      if (prev === null || seconds < prev) {
        localStorage.setItem(`gk_best_${word}`, seconds.toFixed(1));
        return true;
      }
    } catch (_e) {
      // Ignore storage errors in private browsing
    }
    return false;
  }

  function updateTimerDisplay() {
    const elapsed = state.wordStartMs ? (performance.now() - state.wordStartMs) / 1000 : 0;
    const best = getBestTime(state.targetWord);
    const bestStr = best !== null ? `${best.toFixed(1)}s` : "--";
    timerLabel.textContent = `Time: ${elapsed.toFixed(1)}s | Best: ${bestStr}`;
  }

  function startWordTimerIfNeeded() {
    if (state.wordStartMs !== null) return;
    state.wordStartMs = performance.now();
    if (state.timerIntervalId === null) {
      state.timerIntervalId = setInterval(updateTimerDisplay, 100);
    }
  }

  function stopWordTimer() {
    if (state.timerIntervalId !== null) {
      clearInterval(state.timerIntervalId);
      state.timerIntervalId = null;
    }
  }

  function resetWordTimer() {
    stopWordTimer();
    state.wordStartMs = null;
    updateTimerDisplay();
  }

  function shuffleArray(items) {
    const copy = [...items];
    for (let i = copy.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      const tmp = copy[i];
      copy[i] = copy[j];
      copy[j] = tmp;
    }
    return copy;
  }

  function checkWordProgress(typed, target) {
    const cleanTyped = typed.trim().toUpperCase();
    const cleanTarget = target.trim().toUpperCase();
    let matchedPrefix = 0;
    const limit = Math.min(cleanTyped.length, cleanTarget.length);
    for (let i = 0; i < limit; i += 1) {
      if (cleanTyped[i] === cleanTarget[i]) {
        matchedPrefix += 1;
      } else {
        break;
      }
    }
    return {
      typed: cleanTyped,
      target: cleanTarget,
      matchedPrefix,
      completed: Boolean(cleanTarget) && cleanTyped === cleanTarget,
    };
  }

  function buildKeyboard() {
    let idx = 0;
    state.letterButtons = [];
    ROW_SIZES.forEach((count, rowIndex) => {
      const rowEl = rowEls[rowIndex];
      rowEl.innerHTML = "";
      for (let c = 0; c < count; c += 1) {
        const buttonIndex = idx;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "key-btn";
        btn.textContent = state.keyOrder[buttonIndex];
        btn.dataset.fingerTarget = `key-${buttonIndex}`;
        btn.addEventListener("click", () => onKeyClick(buttonIndex));
        rowEl.appendChild(btn);
        state.letterButtons.push(btn);
        idx += 1;
      }
    });
  }

  function syncKeyLabels() {
    state.letterButtons.forEach((btn, idx) => {
      btn.textContent = state.keyOrder[idx];
    });
  }

  function shuffleKeysIfEnabled() {
    if (state.chaosEnabled) {
      state.keyOrder = shuffleArray(state.keyOrder);
      syncKeyLabels();
    }
  }

  function refreshChallenge() {
    const progress = checkWordProgress(state.typedText, state.targetWord);
    challengeLabel.textContent = `TARGET WORD: ${progress.target}   (${progress.matchedPrefix}/${state.targetWord.length} matched)`;

    if (!state.typedText) {
      typedLabel.textContent = "TYPED: _";
    } else {
      const matchedPart = escapeHtml(state.typedText.slice(0, progress.matchedPrefix));
      const restPart = escapeHtml(state.typedText.slice(progress.matchedPrefix));
      typedLabel.innerHTML = `TYPED: <span class="typed-match">${matchedPart}</span><span class="typed-miss">${restPart}</span>`;
    }

    statsLabel.textContent = `Clicks: ${state.clickCount} | Words Won: ${state.wordsCompleted}`;

    if (progress.completed && !state.wordAwarded) {
      state.wordsCompleted += 1;
      state.wordAwarded = true;
      stopWordTimer();
      const elapsed = state.wordStartMs ? (performance.now() - state.wordStartMs) / 1000 : 0;
      const isNewBest = state.wordStartMs ? saveBestTime(state.targetWord, elapsed) : false;
      updateTimerDisplay();
      playWinFanfare();
      const bestMsg = isNewBest ? " (NEW BEST!)" : "";
      statusLabel.textContent = `WORD COMPLETE: ${selfTarget()} in ${elapsed.toFixed(1)}s${bestMsg}!`;
      statsLabel.textContent = `Clicks: ${state.clickCount} | Words Won: ${state.wordsCompleted}`;

      if (autoNextToggle && autoNextToggle.checked) {
        if (state.autoNextTimeoutId) clearTimeout(state.autoNextTimeoutId);
        state.autoNextTimeoutId = setTimeout(() => {
          state.autoNextTimeoutId = null;
          nextWord();
        }, 1500);
      }
    }
  }

  function selfTarget() {
    return state.targetWord;
  }

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function onKeyClick(buttonIndex) {
    startWordTimerIfNeeded();
    playTone(540, 0.06, "sine", 0.07);
    const letter = state.keyOrder[buttonIndex];
    state.typedText += letter;
    state.clickCount += 1;
    if (state.chaosEnabled) {
      state.scrambledClicks += 1;
    }
    statusLabel.textContent = state.chaosEnabled
      ? `Clicked '${letter}' -> keyboard shuffled!`
      : `Clicked '${letter}'`;
    shuffleKeysIfEnabled();
    refreshChallenge();
  }

  function onSpaceClick() {
    startWordTimerIfNeeded();
    playTone(420, 0.05, "sine", 0.06);
    state.typedText += " ";
    state.clickCount += 1;
    shuffleKeysIfEnabled();
    refreshChallenge();
  }

  function onBackspaceClick() {
    playTone(280, 0.06, "triangle", 0.06);
    state.typedText = state.typedText.slice(0, -1);
    state.clickCount += 1;
    shuffleKeysIfEnabled();
    refreshChallenge();
  }

  function nextWord() {
    if (state.autoNextTimeoutId) {
      clearTimeout(state.autoNextTimeoutId);
      state.autoNextTimeoutId = null;
    }
    state.wordIndex = (state.wordIndex + 1) % CHALLENGE_WORDS.length;
    state.targetWord = CHALLENGE_WORDS[state.wordIndex];
    state.typedText = "";
    state.wordAwarded = false;
    resetWordTimer();
    statusLabel.textContent = `New challenge word: ${state.targetWord}`;
    refreshChallenge();
  }

  function clearText() {
    if (state.autoNextTimeoutId) {
      clearTimeout(state.autoNextTimeoutId);
      state.autoNextTimeoutId = null;
    }
    state.typedText = "";
    state.clickCount = 0;
    state.scrambledClicks = 0;
    state.wordAwarded = false;
    resetWordTimer();
    statusLabel.textContent = "Cleared! Click any key or hold your finger steady over a key.";
    refreshChallenge();
  }

  function onChaosToggle() {
    state.chaosEnabled = chaosToggle.checked;
    if (state.chaosEnabled) {
      chaosToggleText.textContent = "Shuffle Chaos ON";
      chaosToggleText.classList.remove("off");
      statusLabel.textContent = "Shuffle Chaos ON — every key click scrambles the keyboard!";
    } else {
      chaosToggleText.textContent = "Shuffle Chaos OFF";
      chaosToggleText.classList.add("off");
      state.keyOrder = [...QWERTY_LETTERS];
      syncKeyLabels();
      statusLabel.textContent = "Shuffle Chaos OFF — standard QWERTY layout";
    }
  }

  async function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
        fullscreenBtn.textContent = "Exit Fullscreen";
      } else {
        await document.exitFullscreen();
        fullscreenBtn.textContent = "Fullscreen";
      }
    } catch (_err) {
      statusLabel.textContent = "Fullscreen is blocked by browser settings.";
    }
  }

  // ---- Pure tracking math mirrored from logic.py ----

  function mapFingerToViewport(fx, fy, fw, fh, vw, vh) {
    const mx = Math.min(Math.max(CONFIG.finger_margin_x, 0), 0.45);
    const my = Math.min(Math.max(CONFIG.finger_margin_y, 0), 0.45);
    const spanX = Math.max(1e-6, 1 - 2 * mx);
    const spanY = Math.max(1e-6, 1 - 2 * my);
    const normX = (fx / fw - mx) / spanX;
    const normY = (fy / fh - my) / spanY;
    const cx = Math.min(Math.max(normX, 0), 1);
    const cy = Math.min(Math.max(normY, 0), 1);
    return [Math.round(cx * (vw - 1)), Math.round(cy * (vh - 1))];
  }

  function smoothCursor(currentPos, targetPos) {
    if (!currentPos) return targetPos;
    const dx = targetPos[0] - currentPos[0];
    const dy = targetPos[1] - currentPos[1];
    const dist = Math.hypot(dx, dy);
    if (dist <= CONFIG.finger_deadzone_px) {
      return currentPos;
    }
    const base = Math.min(Math.max(CONFIG.finger_smoothing, 0.05), 1.0);
    const low = Math.min(0.18, base);
    const high = Math.max(0.78, base);
    const t = Math.min(1.0, dist / 80.0);
    const alpha = low + (high - low) * t;
    return [
      Math.round(currentPos[0] + dx * alpha),
      Math.round(currentPos[1] + dy * alpha),
    ];
  }

  function updateDwellDetector(fingerPos) {
    if (state.cooldownLeft > 0) {
      state.cooldownLeft -= 1;
    }
    if (!fingerPos) {
      state.dwellAnchor = null;
      state.holdFrames = 0;
      return false;
    }
    if (state.cooldownLeft > 0) {
      state.dwellAnchor = fingerPos;
      state.holdFrames = 0;
      return false;
    }
    if (!state.dwellAnchor) {
      state.dwellAnchor = fingerPos;
      state.holdFrames = 1;
      return false;
    }
    const dist = Math.hypot(
      fingerPos[0] - state.dwellAnchor[0],
      fingerPos[1] - state.dwellAnchor[1]
    );
    if (dist > CONFIG.finger_dwell_radius_px) {
      state.dwellAnchor = fingerPos;
      state.holdFrames = 1;
      return false;
    }
    state.holdFrames += 1;
    const required = Math.max(1, CONFIG.finger_dwell_frames);
    if (state.holdFrames >= required) {
      state.dwellAnchor = fingerPos;
      state.holdFrames = 0;
      state.cooldownLeft = CONFIG.finger_cooldown_frames;
      return true;
    }
    return false;
  }

  function describeIndicator(fingerDetected, clicked) {
    const required = Math.max(1, CONFIG.finger_dwell_frames);
    if (clicked) {
      return {
        state: "CLICKED",
        progress: 1.0,
        label: "FINGER CLICK!",
      };
    }
    if (!fingerDetected) {
      return {
        state: "MISSING",
        progress: 0.0,
        label: "SHOW FINGER TO CAMERA",
      };
    }
    if (state.cooldownLeft > 0) {
      return {
        state: "COOLDOWN",
        progress: 0.0,
        label: `COOLDOWN (${state.cooldownLeft})`,
      };
    }
    const progress = Math.min(Math.max(state.holdFrames / required, 0), 1);
    if (state.holdFrames > 1) {
      return {
        state: "HOLDING",
        progress,
        label: `HOLDING (${Math.min(state.holdFrames, required)}/${required})`,
      };
    }
    return {
      state: "TRACKING",
      progress: 0.0,
      label: "TRACKING (hold steady to click)",
    };
  }

  // ---- Client-side skin & bright-pointer fingertip detection ----

  function detectFingertip(imageData) {
    const data = imageData.data;
    const total = PROC_W * PROC_H;
    const mask = new Uint8Array(total);
    const mode = trackerModeSelect.value;
    const maskFace = maskFaceToggle.checked;

    const faceCx = PROC_W * 0.5;
    const faceCy = PROC_H * 0.42;
    const faceRx = PROC_W * 0.16;
    const faceRy = PROC_H * 0.24;

    for (let y = 0; y < PROC_H; y += 1) {
      for (let x = 0; x < PROC_W; x += 1) {
        const idx = y * PROC_W + x;
        if (maskFace && mode === "skin") {
          const nx = (x - faceCx) / faceRx;
          const ny = (y - faceCy) / faceRy;
          if (nx * nx + ny * ny <= 1.0) {
            continue;
          }
        }

        const p = idx * 4;
        const r = data[p];
        const g = data[p + 1];
        const b = data[p + 2];

        if (mode === "bright") {
          const luma = 0.299 * r + 0.587 * g + 0.114 * b;
          if (luma >= 232) {
            mask[idx] = 1;
          }
        } else {
          // YCrCb + HSV skin segmentation (default or calibrated)
          const sb = state.skinBounds;
          const Y = 0.299 * r + 0.587 * g + 0.114 * b;
          const Cr = (r - Y) * 0.713 + 128;
          const Cb = (b - Y) * 0.564 + 128;
          if (Y < sb.yMin || Cr < sb.crMin || Cr > sb.crMax || Cb < sb.cbMin || Cb > sb.cbMax) {
            continue;
          }

          const maxC = Math.max(r, g, b);
          const minC = Math.min(r, g, b);
          const delta = maxC - minC;
          const v = maxC;
          const s = maxC === 0 ? 0 : (delta / maxC) * 255;
          let h = 0;
          if (delta > 0) {
            if (maxC === r) {
              h = 60 * (((g - b) / delta) % 6);
            } else if (maxC === g) {
              h = 60 * ((b - r) / delta + 2);
            } else {
              h = 60 * ((r - g) / delta + 4);
            }
            if (h < 0) h += 360;
          }
          const h180 = h / 2;
          if (h180 >= 0 && h180 <= sb.hMax && s >= sb.sMin && s <= sb.sMax && v >= sb.vMin) {
            mask[idx] = 1;
          }
        }
      }
    }

    // Connected-component labeling to pick largest valid blob & topmost fingertip
    const visited = new Uint8Array(total);
    const queue = new Int32Array(total);
    const minArea = mode === "bright" ? 12 : 48;
    let bestBlob = null;

    for (let i = 0; i < total; i += 1) {
      if (mask[i] === 0 || visited[i] === 1) continue;
      let head = 0;
      let tail = 0;
      queue[tail++] = i;
      visited[i] = 1;

      let area = 0;
      let minX = PROC_W;
      let maxX = 0;
      let minY = PROC_H;
      let maxY = 0;
      let tipX = 0;
      let tipY = PROC_H;

      while (head < tail) {
        const cur = queue[head++];
        const cx = cur % PROC_W;
        const cy = (cur - cx) / PROC_W;
        area += 1;
        if (cx < minX) minX = cx;
        if (cx > maxX) maxX = cx;
        if (cy < minY) minY = cy;
        if (cy > maxY) maxY = cy;
        if (cy < tipY) {
          tipY = cy;
          tipX = cx;
        }

        // 4-neighbor expansion
        if (cx > 0) {
          const n = cur - 1;
          if (mask[n] && !visited[n]) {
            visited[n] = 1;
            queue[tail++] = n;
          }
        }
        if (cx + 1 < PROC_W) {
          const n = cur + 1;
          if (mask[n] && !visited[n]) {
            visited[n] = 1;
            queue[tail++] = n;
          }
        }
        if (cy > 0) {
          const n = cur - PROC_W;
          if (mask[n] && !visited[n]) {
            visited[n] = 1;
            queue[tail++] = n;
          }
        }
        if (cy + 1 < PROC_H) {
          const n = cur + PROC_W;
          if (mask[n] && !visited[n]) {
            visited[n] = 1;
            queue[tail++] = n;
          }
        }
      }

      if (area >= minArea && (!bestBlob || area > bestBlob.area)) {
        bestBlob = {
          area,
          tipX,
          tipY,
          box: [minX, minY, maxX - minX + 1, maxY - minY + 1],
        };
      }
    }

    if (!bestBlob) {
      return { detected: false, mask };
    }
    return {
      detected: true,
      tipX: bestBlob.tipX,
      tipY: bestBlob.tipY,
      box: bestBlob.box,
      mask,
    };
  }

  // ---- UI Rendering helpers ----

  function updateIndicatorUI(indicator, flashActive) {
    indicatorBadge.className = "indicator-badge";
    let progress = indicator.progress;
    let color = "#64748b";

    if (flashActive || indicator.state === "CLICKED") {
      indicatorBadge.classList.add("state-clicked");
      indicatorBadge.textContent = "FINGER CLICK!";
      progress = 1.0;
      color = "#ffd166";
    } else if (indicator.state === "HOLDING") {
      indicatorBadge.classList.add("state-holding");
      indicatorBadge.textContent = indicator.label;
      color = "#f59e0b";
    } else if (indicator.state === "COOLDOWN") {
      indicatorBadge.classList.add("state-cooldown");
      indicatorBadge.textContent = indicator.label;
      color = "#6366f1";
    } else if (indicator.state === "TRACKING") {
      indicatorBadge.classList.add("state-tracking");
      indicatorBadge.textContent = indicator.label;
      color = "#22c55e";
    } else {
      indicatorBadge.textContent = indicator.label;
      color = "#3b82f6";
    }

    indicatorLed.style.background = color;
    indicatorBarFill.style.background = color;
    indicatorBarFill.style.width = `${Math.round(progress * 100)}%`;

    cursorRingProgress.style.stroke = color;
    cursorRingProgress.style.strokeDashoffset = String(RING_CIRCUMFERENCE * (1 - progress));
  }

  function clearHoverHighlight() {
    if (state.hoveredEl) {
      state.hoveredEl.classList.remove("finger-hover", "finger-holding");
      state.hoveredEl = null;
    }
  }

  function findHoveredElement(pos) {
    if (!pos) return null;
    const targets = document.querySelectorAll("[data-finger-target]");
    for (const el of targets) {
      const rect = el.getBoundingClientRect();
      if (
        rect.width > 1 &&
        rect.height > 1 &&
        pos[0] >= rect.left &&
        pos[0] < rect.right &&
        pos[1] >= rect.top &&
        pos[1] < rect.bottom
      ) {
        return el;
      }
    }
    return null;
  }

  function updateHoverHighlight(el, indicatorState) {
    if (state.hoveredEl && state.hoveredEl !== el) {
      state.hoveredEl.classList.remove("finger-hover", "finger-holding");
    }
    state.hoveredEl = el;
    if (el) {
      el.classList.remove("finger-hover", "finger-holding");
      el.classList.add(indicatorState === "HOLDING" ? "finger-holding" : "finger-hover");
    }
  }

  function triggerElementClick(el) {
    if (!el) return false;
    el.classList.add("finger-flash");
    setTimeout(() => el.classList.remove("finger-flash"), 220);

    if (el.tagName === "LABEL") {
      const input = el.querySelector("input");
      if (input) input.click();
    } else {
      el.click();
    }
    return true;
  }

  function drawRadar(focusPos, vw, vh) {
    const rw = radarCanvas.width;
    const rh = radarCanvas.height;
    radarCtx.fillStyle = "#0e1118";
    radarCtx.fillRect(0, 0, rw, rh);

    radarCtx.strokeStyle = "#1f2638";
    radarCtx.lineWidth = 1;
    radarCtx.beginPath();
    radarCtx.moveTo(rw / 2, 0);
    radarCtx.lineTo(rw / 2, rh);
    radarCtx.moveTo(0, rh / 2);
    radarCtx.lineTo(rw, rh / 2);
    radarCtx.stroke();

    if (focusPos && vw > 0 && vh > 0) {
      const dx = Math.round((focusPos[0] / Math.max(vw - 1, 1)) * (rw - 16)) + 8;
      const dy = Math.round((focusPos[1] / Math.max(vh - 1, 1)) * (rh - 16)) + 8;
      radarCtx.fillStyle = "#7ef29d";
      radarCtx.strokeStyle = "#ffffff";
      radarCtx.lineWidth = 2;
      radarCtx.beginPath();
      radarCtx.arc(dx, dy, 6, 0, Math.PI * 2);
      radarCtx.fill();
      radarCtx.stroke();
    }
  }

  function drawCameraOverlay(detection, indicator, flashActive) {
    const cw = cameraCanvas.width;
    const ch = cameraCanvas.height;

    // Transparent overlay over the live <video> element
    cameraCtx.clearRect(0, 0, cw, ch);

    const scaleX = cw / PROC_W;
    const scaleY = ch / PROC_H;

    // Subtle green overlay for detected skin/pointer pixels
    if (detection.mask) {
      cameraCtx.fillStyle = "rgba(34, 197, 94, 0.25)";
      for (let y = 0; y < PROC_H; y += 2) {
        for (let x = 0; x < PROC_W; x += 2) {
          if (detection.mask[y * PROC_W + x]) {
            cameraCtx.fillRect(x * scaleX, y * scaleY, scaleX * 2, scaleY * 2);
          }
        }
      }
    }

    // Active tracking bounds rectangle
    const bx1 = Math.round(cw * CONFIG.finger_margin_x);
    const by1 = Math.max(46, Math.round(ch * CONFIG.finger_margin_y));
    const bx2 = Math.round(cw * (1 - CONFIG.finger_margin_x));
    const by2 = Math.round(ch * (1 - CONFIG.finger_margin_y));
    cameraCtx.strokeStyle = "#5a8cff";
    cameraCtx.lineWidth = 2;
    cameraCtx.strokeRect(bx1, by1, bx2 - bx1, by2 - by1);

    // Optional face-exclusion guide oval
    if (maskFaceToggle.checked && trackerModeSelect.value === "skin") {
      cameraCtx.strokeStyle = "rgba(154, 164, 191, 0.35)";
      cameraCtx.setLineDash([4, 4]);
      cameraCtx.beginPath();
      cameraCtx.ellipse(cw * 0.5, ch * 0.42, cw * 0.16, ch * 0.24, 0, 0, Math.PI * 2);
      cameraCtx.stroke();
      cameraCtx.setLineDash([]);
    }

    if (detection.detected) {
      const [hx, hy, hw, hh] = detection.box;
      cameraCtx.strokeStyle = "#ffb400";
      cameraCtx.lineWidth = 1.5;
      cameraCtx.strokeRect(hx * scaleX, hy * scaleY, hw * scaleX, hh * scaleY);

      const tx = detection.tipX * scaleX;
      const ty = detection.tipY * scaleY;
      cameraCtx.fillStyle = "#ff5000";
      cameraCtx.beginPath();
      cameraCtx.arc(tx, ty, 7, 0, Math.PI * 2);
      cameraCtx.fill();
      cameraCtx.strokeStyle = "#ffffff";
      cameraCtx.lineWidth = 2;
      cameraCtx.stroke();
    }

    // Top HUD strip on camera canvas
    cameraCtx.fillStyle = "#12141c";
    cameraCtx.fillRect(0, 0, cw, 40);

    let barColor = "#505a6e";
    let badgeText = "NO FINGER";
    if (flashActive || indicator.state === "CLICKED") {
      barColor = "#ffd700";
      badgeText = "CLICK!";
    } else if (indicator.state === "HOLDING") {
      barColor = "#ffaf00";
      badgeText = indicator.label;
    } else if (indicator.state === "COOLDOWN") {
      barColor = "#828cdc";
      badgeText = `WAIT ${state.cooldownLeft}`;
    } else if (indicator.state === "TRACKING") {
      barColor = "#50eb82";
      badgeText = "TRACKING";
    }

    cameraCtx.fillStyle = "#2d3241";
    cameraCtx.fillRect(10, 24, cw - 150, 10);
    cameraCtx.fillStyle = barColor;
    const fillRatio = flashActive ? 1.0 : indicator.progress;
    cameraCtx.fillRect(10, 24, Math.round((cw - 150) * fillRatio), 10);

    cameraCtx.fillStyle = barColor;
    cameraCtx.fillRect(cw - 130, 6, 120, 28);
    cameraCtx.fillStyle = "#12141c";
    cameraCtx.font = "bold 12px Segoe UI, sans-serif";
    cameraCtx.fillText(badgeText.slice(0, 14), cw - 122, 24);

    cameraCtx.fillStyle = "#f0f0f0";
    cameraCtx.font = "bold 12px Segoe UI, sans-serif";
    const tipStr = detection.detected
      ? `Tip (${detection.tipX}, ${detection.tipY})`
      : "Raise finger above/beside oval";
    cameraCtx.fillText(tipStr, 10, 18);

    if (flashActive) {
      cameraCtx.strokeStyle = "#ffd700";
      cameraCtx.lineWidth = 4;
      cameraCtx.strokeRect(2, 2, cw - 4, ch - 4);
    }
  }

  function processCameraFrame(nowMs) {
    if (!state.fingerActive) return;
    state.rafId = requestAnimationFrame(processCameraFrame);

    if (nowMs - state.lastFrameMs >= 33 && webcamVideo.readyState >= 2) {
      state.lastFrameMs = nowMs;
      try {

      // Mirror video into offscreen analysis canvas
      procCtx.save();
      procCtx.translate(PROC_W, 0);
      procCtx.scale(-1, 1);
      procCtx.drawImage(webcamVideo, 0, 0, PROC_W, PROC_H);
      procCtx.restore();

      const imageData = procCtx.getImageData(0, 0, PROC_W, PROC_H);
      let detection;
      if (
        trackerModeSelect.value === "index" &&
        typeof window.Hands === "function" &&
        !state.mpFailed
      ) {
        try {
          if (!state.mpHands) {
            state.mpHands = new window.Hands({
              locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}`,
            });
            state.mpHands.setOptions({
              maxNumHands: 1,
              modelComplexity: 0,
              minDetectionConfidence: 0.6,
              minTrackingConfidence: 0.5,
            });
            state.mpHands.onResults((results) => {
              state.mpBusy = false;
              const lm = results.multiHandLandmarks && results.multiHandLandmarks[0];
              if (lm && lm[8]) {
                const tipX = Math.max(0, Math.min(PROC_W - 1, Math.round(lm[8].x * PROC_W)));
                const tipY = Math.max(0, Math.min(PROC_H - 1, Math.round(lm[8].y * PROC_H)));
                let minX = PROC_W, minY = PROC_H, maxX = 0, maxY = 0;
                for (const p of lm) {
                  const px = Math.round(p.x * PROC_W);
                  const py = Math.round(p.y * PROC_H);
                  if (px < minX) minX = px;
                  if (px > maxX) maxX = px;
                  if (py < minY) minY = py;
                  if (py > maxY) maxY = py;
                }
                const rawPinch = lm[4]
                  ? Math.hypot(lm[4].x - lm[8].x, lm[4].y - lm[8].y)
                  : 1.0;
                const handScale = lm[0] && lm[9]
                  ? Math.max(0.05, Math.hypot(lm[0].x - lm[9].x, lm[0].y - lm[9].y))
                  : 0.2;
                const pinchRatio = rawPinch / handScale;
                state.mpDetection = {
                  detected: true,
                  tipX,
                  tipY,
                  pinching: pinchRatio < 0.45,
                  box: [
                    Math.max(0, minX),
                    Math.max(0, minY),
                    Math.max(1, maxX - minX),
                    Math.max(1, maxY - minY),
                  ],
                };
              } else {
                state.mpDetection = { detected: false, tipX: 0, tipY: 0, box: null, pinching: false };
              }
            });
          }
          if (!state.mpBusy) {
            state.mpBusy = true;
            state.mpHands.send({ image: procCanvas }).catch(() => {
              state.mpBusy = false;
              state.mpFailed = true;
            });
          }
          detection = state.mpDetection;
        } catch (_err) {
          state.mpFailed = true;
          detection = detectFingertip(imageData);
        }
      } else {
        detection = detectFingertip(imageData);
      }

      const vw = window.innerWidth;
      const vh = window.innerHeight;

      if (detection.detected) {
        const target = mapFingerToViewport(
          detection.tipX,
          detection.tipY,
          PROC_W,
          PROC_H,
          vw,
          vh
        );
        state.focusPos = smoothCursor(state.focusPos, target);
        fingerCursor.classList.remove("hidden");
        fingerCursor.style.left = `${state.focusPos[0]}px`;
        fingerCursor.style.top = `${state.focusPos[1]}px`;
        cameraCoordsEl.textContent = `Finger (Camera): (${detection.tipX}, ${detection.tipY}) / ${PROC_W}x${PROC_H}`;
        focusCoordsEl.textContent = `Screen Target:   (${state.focusPos[0]}, ${state.focusPos[1]})`;
      } else {
        cameraCoordsEl.textContent = "Finger (Camera): --";
        focusCoordsEl.textContent = "Screen Target:   --";
      }

      const dwellClicked = updateDwellDetector(detection.detected ? state.focusPos : null);
      const isPinching = Boolean(detection.detected && detection.pinching);
      let pinchClicked = false;
      if (isPinching && !state.wasPinching && state.cooldownLeft === 0 && state.focusPos) {
        pinchClicked = true;
        state.cooldownLeft = Math.max(0, CONFIG.finger_cooldown_frames);
        state.dwellAnchor = state.focusPos;
        state.holdFrames = 0;
        triggerHoverClick(state.focusPos);
      }
      state.wasPinching = isPinching;

      if (dwellClicked || pinchClicked) {
        state.clickFlashLeft = Math.max(1, CONFIG.click_indicator_frames);
      } else if (state.clickFlashLeft > 0) {
        state.clickFlashLeft -= 1;
      }

      const indicator = describeIndicator(detection.detected, clicked);
      const flashActive = state.clickFlashLeft > 0;
      updateIndicatorUI(indicator, flashActive);
      drawCameraOverlay(detection, indicator, flashActive);
      drawRadar(detection.detected ? state.focusPos : null, vw, vh);

      const hovered = findHoveredElement(detection.detected ? state.focusPos : null);
      updateHoverHighlight(hovered, indicator.state);
      hoverCoordsEl.textContent = hovered
        ? `Hovered Target:  ${hovered.textContent.trim().slice(0, 16)}`
        : "Hovered Target:  --";

      if (clicked && hovered) {
        triggerElementClick(hovered);
      } else if (clicked) {
        statusLabel.textContent = `Finger click at (${state.focusPos[0]}, ${state.focusPos[1]}) (aim over a key to type)`;
      }
      } catch (err) {
        console.error("Camera frame error:", err);
      }
    }
  }

  async function startFingerTracking() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      statusLabel.textContent =
        "Webcam API unavailable (requires HTTPS or localhost). You can still play with mouse/touch!";
      return;
    }

    try {
      state.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      webcamVideo.srcObject = state.stream;
      await webcamVideo.play();

      state.fingerActive = true;
      state.focusPos = null;
      state.dwellAnchor = null;
      state.holdFrames = 0;
      state.cooldownLeft = 0;
      state.clickFlashLeft = 0;

      cameraPlaceholder.classList.add("hidden");
      fingerBtn.textContent = "Stop Finger Control";
      fingerBtn.className = "btn btn-gold";
      statusLabel.textContent =
        "Finger control active! Point a finger above/beside the oval and hold steady over a key to click.";
      updateIndicatorUI(describeIndicator(false, false), false);
      state.rafId = requestAnimationFrame(processCameraFrame);
    } catch (err) {
      statusLabel.textContent = `Camera permission error: ${err.message || err}`;
      stopFingerTracking();
    }
  }

  function stopFingerTracking() {
    state.fingerActive = false;
    if (state.rafId !== null) {
      cancelAnimationFrame(state.rafId);
      state.rafId = null;
    }
    if (state.stream) {
      state.stream.getTracks().forEach((track) => track.stop());
      state.stream = null;
    }
    webcamVideo.srcObject = null;

    clearHoverHighlight();
    fingerCursor.classList.add("hidden");
    cameraPlaceholder.classList.remove("hidden");
    cameraCtx.clearRect(0, 0, cameraCanvas.width, cameraCanvas.height);
    drawRadar(null, 1, 1);

    indicatorBadge.className = "indicator-badge";
    indicatorBadge.textContent = "FINGER CONTROL OFF";
    indicatorLed.style.background = "#64748b";
    indicatorBarFill.style.background = "#64748b";
    indicatorBarFill.style.width = "0%";
    cameraCoordsEl.textContent = "Finger (Camera): --";
    focusCoordsEl.textContent = "Screen Target:   --";
    hoverCoordsEl.textContent = "Hovered Target:  --";

    fingerBtn.textContent = "Start Finger Control";
    fingerBtn.className = "btn btn-green";
    statusLabel.textContent = "Finger control stopped.";
  }

  function toggleFingerTracking() {
    if (state.fingerActive) {
      stopFingerTracking();
    } else {
      startFingerTracking();
    }
  }

  // Wire up controls
  chaosToggle.addEventListener("change", onChaosToggle);
  fingerBtn.addEventListener("click", toggleFingerTracking);
  clearBtn.addEventListener("click", clearText);
  nextWordBtn.addEventListener("click", nextWord);
  fullscreenBtn.addEventListener("click", toggleFullscreen);
  spaceBtn.addEventListener("click", onSpaceClick);
  backspaceBtn.addEventListener("click", onBackspaceClick);

  dwellSlider.addEventListener("input", () => {
    const val = parseInt(dwellSlider.value, 10);
    CONFIG.finger_dwell_frames = val;
    dwellVal.textContent = String(val);
  });

  smoothSlider.addEventListener("input", () => {
    const val = parseFloat(smoothSlider.value);
    CONFIG.finger_smoothing = val;
    smoothVal.textContent = val.toFixed(2);
  });

  resetCalBtn.addEventListener("click", () => {
    state.skinBounds = {
      yMin: 45,
      crMin: 133,
      crMax: 173,
      cbMin: 77,
      cbMax: 127,
      hMax: 25,
      sMin: 30,
      sMax: 225,
      vMin: 50,
    };
    calHint.textContent = "Skin calibration reset to default YCrCb + HSV.";
  });

  cameraCanvas.addEventListener("click", (ev) => {
    if (!state.fingerActive || webcamVideo.readyState < 2) return;
    const rect = cameraCanvas.getBoundingClientRect();
    const px = Math.floor(((ev.clientX - rect.left) / rect.width) * PROC_W);
    const py = Math.floor(((ev.clientY - rect.top) / rect.height) * PROC_H);
    const img = procCtx.getImageData(
      Math.max(0, Math.min(PROC_W - 5, px - 2)),
      Math.max(0, Math.min(PROC_H - 5, py - 2)),
      5,
      5
    ).data;

    let sumCr = 0;
    let sumCb = 0;
    const count = img.length / 4;
    for (let i = 0; i < img.length; i += 4) {
      const r = img[i];
      const g = img[i + 1];
      const b = img[i + 2];
      const Y = 0.299 * r + 0.587 * g + 0.114 * b;
      sumCr += (r - Y) * 0.713 + 128;
      sumCb += (b - Y) * 0.564 + 128;
    }
    const avgCr = sumCr / count;
    const avgCb = sumCb / count;
    state.skinBounds = {
      yMin: 35,
      crMin: Math.max(100, Math.round(avgCr - 22)),
      crMax: Math.min(200, Math.round(avgCr + 22)),
      cbMin: Math.max(55, Math.round(avgCb - 22)),
      cbMax: Math.min(155, Math.round(avgCb + 22)),
      hMax: 35,
      sMin: 20,
      sMax: 240,
      vMin: 40,
    };
    calHint.textContent = `Calibrated skin (Cr:${Math.round(avgCr)}, Cb:${Math.round(avgCb)}).`;
  });

  // Physical keyboard support for quick testing without camera
  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target && ["INPUT", "SELECT", "TEXTAREA"].includes(event.target.tagName)) return;

    if (event.key === "Backspace") {
      event.preventDefault();
      onBackspaceClick();
    } else if (event.key === " ") {
      event.preventDefault();
      onSpaceClick();
    } else if (/^[a-zA-Z]$/.test(event.key)) {
      const upper = event.key.toUpperCase();
      const idx = state.keyOrder.indexOf(upper);
      if (idx !== -1) {
        onKeyClick(idx);
      }
    }
  });

  // Initial render
  buildKeyboard();
  refreshChallenge();
  updateTimerDisplay();
  drawRadar(null, 1, 1);
})();
