<script lang="ts">
  /*
    Game Component Template - Summetry implementation

    Use this structure for Svelte game components.
    Keep each section focused. If a function starts doing work from several
    sections, split it or move the logic to the section that owns it.
  */

  // ---------------------------------------------------------------------------
  // Imports & Setup
  // Purpose: Bring in framework tools, UI components, stores, helpers, and events.
  // Contains: onMount, createEventDispatcher, icons, child components, utilities.
  // Guideline: Group imports by source: Svelte, third-party packages, local app code.
  // ---------------------------------------------------------------------------
  import { onMount } from 'svelte';
  import HelpModal from './HelpModal.svelte';
  import StatsModal from './StatsModal.svelte';
  import ShareSummary from './ShareSummary.svelte';

  // ---------------------------------------------------------------------------
  // Config & Props
  // Purpose: Define parent inputs and fixed values that shape the game.
  // Contains: grid size, max attempts, mode, API base URL, exported props.
  // Guideline: Put values here when they configure the whole game.
  // ---------------------------------------------------------------------------
  let { defaultMode = 'daily' } = $props();

  // ---------------------------------------------------------------------------
  // Types & Interfaces
  // Purpose: Describe the shape of game data.
  // Contains: GameMode, CellState, Cell, Stats, API response types.
  // Guideline: Use types for repeated structures and limited valid states.
  // ---------------------------------------------------------------------------
  type GameMode = 'daily' | 'practice';
  type GameStatus =
    | 'starting'
    | 'typing'
    | 'checking'
    | 'revealing'
    | 'rowComplete'
    | 'won'
    | 'lost';

  interface Cell {
    val: number | null;
    isClue: boolean;
    userFormula?: string | null;
  }

  interface GameSession {
    seed: number;
    startSeed: number;
    sessionToken: string;
    status: GameStatus;
    grid: Cell[][];
    startPuzzle: (number | null)[][];
    normalGrid?: Cell[][];
    variablesGrid?: Cell[][];
    variablesMode?: boolean;
    boardId: string;
    difficulty: string;
    magicSum: number;
    solveTime: number; 
    showAnswer: boolean;
    solution: number[][] | null;
    varValues?: Record<'x' | 'y' | 'z', number | null>;
  }

  interface Stats {
    played: number;
    won: number;
    currentStreak: number;
    maxStreak: number;
    solveTimes: number[];
  }

  // ---------------------------------------------------------------------------
  // Persistent Storage Helpers
  // Purpose: Safely read and write browser storage.
  // Contains: storage keys, safe localStorage wrappers, date helpers.
  // Guideline: Keep raw localStorage access inside helpers.
  // ---------------------------------------------------------------------------
  const PRACTICE_STATE_KEY = 'summetry-practice';
  const DAILY_STATE_KEY = (date: string) => `summetry-daily-${date}`;

  const storage = {
    get: (key: string) => {
      try {
        return localStorage.getItem(key);
      } catch {
        return null;
      }
    },
    set: (key: string, value: string) => {
      try {
        localStorage.setItem(key, value);
      } catch {}
    },
    remove: (key: string) => {
      try {
        localStorage.removeItem(key);
      } catch {}
    }
  };

  function todayKey() {
    return DAILY_STATE_KEY(currentDailyDate.toDateString());
  }

  // ---------------------------------------------------------------------------
  // Stats System
  // Purpose: Track long-term player performance.
  // Contains: loadStats, saveStats, updateStats, streaks, win percentage.
  // Guideline: Only update stats when a real game ends.
  // ---------------------------------------------------------------------------
  function loadStats(): Stats {
    try {
      const data = storage.get('summetry-stats');
      return data ? JSON.parse(data) : { played: 0, won: 0, currentStreak: 0, maxStreak: 0, solveTimes: [] };
    } catch {
      return { played: 0, won: 0, currentStreak: 0, maxStreak: 0, solveTimes: [] };
    }
  }

  function saveStats(stats: Stats) {
    storage.set('summetry-stats', JSON.stringify(stats));
  }

  function updateStats(won: boolean, solveTime: number) {
    const stats = loadStats();
    stats.played += 1;
    if (won) {
      stats.won += 1;
      stats.currentStreak += 1;
      stats.maxStreak = Math.max(stats.currentStreak, stats.maxStreak);
      stats.solveTimes.push(solveTime);
    } else {
      stats.currentStreak = 0;
    }
    saveStats(stats);
  }

  // ---------------------------------------------------------------------------
  // Share System
  // Purpose: Build and share the final result.
  // Contains: buildShareSummary, shareResult, clipboard fallback.
  // Guideline: Sharing should read final state, not mutate game state.
  // ---------------------------------------------------------------------------
  // Handled cleanly inside ShareSummary helper component

  // ---------------------------------------------------------------------------
  // Core Game State
  // Purpose: Store reactive values for the current session and UI.
  // Contains: active session, animation task, loading flags, UI flags.
  // Guideline: Keep state names explicit and avoid duplicate sources of truth.
  // ---------------------------------------------------------------------------
  let session = $state<GameSession | null>(null);
  let activeAnimation = $state<{ type: string; payload?: unknown } | null>(null);
  let mounted = $state(false);
  let isOnline = $state(true);

  let mode = $state<GameMode>(defaultMode);
  let selectedCell = $state<{ r: number; c: number } | null>(null);
  let showHelp = $state(false);
  let showStats = $state(false);
  let timerInterval: any = null;
  let variablesMode = $state(false);
  let currentDailyDate = $state(new Date());

  let formulaInput = $state("");
  let formulaError = $state("");
  let formulaStatus = $state("");
  let isLoadingBoard = $state(false);
  let boardLoadError = $state<string | null>(null);
  // Toast Notifications
  let toastMessage = $state<string | null>(null);
  let toastTimeout: any = null;

  function showToast(msg: string) {
    toastMessage = msg;
    if (toastTimeout) clearTimeout(toastTimeout);
    toastTimeout = setTimeout(() => {
      toastMessage = null;
    }, 4000);
  }
  interface EvalResult {
    valid: boolean;
    reason?: string;
    resolved?: boolean;
    value?: number | null;
  }

  function evaluateFormula(formulaStr: string, varValues: Record<'x' | 'y' | 'z', number | null>): EvalResult {
    const clean = formulaStr.replace(/\s+/g, '').toLowerCase();
    if (!/^[xyz0-9+\-]+$/.test(clean)) {
      return { valid: false, reason: "Only x, y, z, numbers, +, and - are allowed." };
    }
    const varsInFormula: ('x'|'y'|'z')[] = [];
    if (clean.includes('x')) varsInFormula.push('x');
    if (clean.includes('y')) varsInFormula.push('y');
    if (clean.includes('z')) varsInFormula.push('z');
    let hasUnresolved = false;
    let substituted = clean;
    for (const v of varsInFormula) {
      const val = varValues[v];
      if (val === null || val === undefined) {
        hasUnresolved = true;
      } else {
        substituted = substituted.replace(new RegExp(v, 'g'), val.toString());
      }
    }
    const dummySub = clean.replace(/x/g, '1').replace(/y/g, '1').replace(/z/g, '1');
    let isValidSyntax = false;
    try {
      const testVal = Function('"use strict"; return (' + dummySub + ')')();
      isValidSyntax = typeof testVal === 'number' && !isNaN(testVal);
    } catch (e) {
      isValidSyntax = false;
    }
    if (!isValidSyntax) {
      return { valid: false, reason: "Invalid mathematical expression syntax." };
    }
    if (hasUnresolved) {
      return { valid: true, resolved: false, value: null };
    }
    try {
      const resolvedVal = Function('"use strict"; return (' + substituted + ')')();
      return { valid: true, resolved: true, value: resolvedVal };
    } catch (e) {
      return { valid: false, reason: "Error evaluating expression." };
    }
  }

  // ---------------------------------------------------------------------------
  // Derived Helpers
  // Purpose: Small calculations used by multiple sections.
  // Contains: gameId, gameInProgress, sleep, format helpers.
  // Guideline: Keep helpers small and mostly side-effect-free.
  // ---------------------------------------------------------------------------
  function getCellVariableLabel(r: number, c: number, cellVal: number | null): string {
    if (!session) return cellVal !== null ? String(cellVal) : '';
    const cell = session.grid[r][c];
    
    if (variablesMode && cell.userFormula) {
      const res = evaluateFormula(cell.userFormula, session.varValues || { x: null, y: null, z: null });
      if (res.valid && res.resolved && res.value !== null && res.value !== undefined) {
        return String(res.value);
      } else {
        return cell.userFormula;
      }
    }
    
    return cellVal !== null ? String(cellVal) : '';
  }
  function inputAllowed() {
    return session?.status === 'typing';
  }

  function parseFormulaTerms(formulaStr: string) {
    const clean = formulaStr.replace(/\s+/g, '').toLowerCase();
    
    let xCoeff = 0;
    let yCoeff = 0;
    let zCoeff = 0;
    let constant = 0;
    
    let formatted = clean;
    if (!formatted.startsWith('+') && !formatted.startsWith('-')) {
      formatted = '+' + formatted;
    }
    
    const matches = formatted.matchAll(/([+-])(\d+|[xyz])/g);
    for (const match of matches) {
      const sign = match[1] === '-' ? -1 : 1;
      const val = match[2];
      if (val === 'x') {
        xCoeff += sign;
      } else if (val === 'y') {
        yCoeff += sign;
      } else if (val === 'z') {
        zCoeff += sign;
      } else {
        constant += sign * parseInt(val);
      }
    }
    
    return { xCoeff, yCoeff, zCoeff, constant };
  }

  function getLineSumDetails(cells: Cell[]) {
    let constantSum = 0;
    let totalXCoeff = 0;
    let totalYCoeff = 0;
    let totalZCoeff = 0;
    let hasUnresolved = false;
    let allCellsFilled = true;
    
    const varValues = session?.varValues || { x: null, y: null, z: null };

    for (const cell of cells) {
      if (cell.val === null && !cell.userFormula) {
        allCellsFilled = false;
      }
      
      if (cell.userFormula && variablesMode) {
        const res = evaluateFormula(cell.userFormula, varValues);
        if (res.valid && res.resolved && res.value !== null && res.value !== undefined) {
          constantSum += res.value;
        } else {
          hasUnresolved = true;
          const parsed = parseFormulaTerms(cell.userFormula);
          totalXCoeff += parsed.xCoeff;
          totalYCoeff += parsed.yCoeff;
          totalZCoeff += parsed.zCoeff;
          constantSum += parsed.constant;
        }
      } else if (cell.val !== null) {
        constantSum += cell.val;
      }
    }

    if (!hasUnresolved) {
      return { parts: [{ type: 'digit', text: String(constantSum) }], complete: allCellsFilled, sum: constantSum };
    }

    interface LineSumPart {
      type: 'digit' | 'var' | 'op';
      text: string;
    }
    const parts: LineSumPart[] = [];
    
    if (constantSum !== 0 || (totalXCoeff === 0 && totalYCoeff === 0 && totalZCoeff === 0)) {
      parts.push({ type: 'digit', text: String(constantSum) });
    }

    const addVarTerm = (coeff: number, name: string) => {
      if (coeff === 0) return;
      const sign = coeff > 0 ? '+' : '-';
      if (parts.length > 0) {
        parts.push({ type: 'op', text: ` ${sign} ` });
      } else if (sign === '-') {
        parts.push({ type: 'op', text: '-' });
      }
      
      const absCoeff = Math.abs(coeff);
      const coeffText = absCoeff === 1 ? '' : String(absCoeff);
      parts.push({ type: 'var', text: `${coeffText}${name}` });
    };

    addVarTerm(totalXCoeff, 'x');
    addVarTerm(totalYCoeff, 'y');
    addVarTerm(totalZCoeff, 'z');

    return { parts, complete: false, sum: 0 };
  }

  function getRowSumDetails(rIdx: number) {
    if (!session) return { parts: [], match: false };
    const cells = session.grid[rIdx];
    const details = getLineSumDetails(cells);
    return {
      parts: details.parts,
      match: details.complete && details.sum === session.magicSum
    };
  }

  function getColSumDetails(cIdx: number) {
    if (!session) return { parts: [], match: false };
    const cells = [0, 1, 2, 3, 4].map(r => session!.grid[r][cIdx]);
    const details = getLineSumDetails(cells);
    return {
      parts: details.parts,
      match: details.complete && details.sum === session.magicSum
    };
  }

  function getDiag1SumDetails() {
    if (!session) return { parts: [], match: false };
    const cells = [0, 1, 2, 3, 4].map(i => session!.grid[i][i]);
    const details = getLineSumDetails(cells);
    return {
      parts: details.parts,
      match: details.complete && details.sum === session.magicSum
    };
  }

  function getDiag2SumDetails() {
    if (!session) return { parts: [], match: false };
    const cells = [0, 1, 2, 3, 4].map(i => session!.grid[i][4 - i]);
    const details = getLineSumDetails(cells);
    return {
      parts: details.parts,
      match: details.complete && details.sum === session.magicSum
    };
  }

  // ---------------------------------------------------------------------------
  // API Layer
  // Purpose: Handle backend communication and request errors.
  // Contains: apiRequest, start request, submit/check request, answer request.
  // Guideline: Keep fetch/error handling here so gameplay logic stays readable.
  // ---------------------------------------------------------------------------
  async function apiRequest(path: string, options = {}) {
    const response = await fetch(path, options);
    if (!response.ok) {
      throw new Error(`API error: ${response.statusText}`);
    }
    return response.json();
  }

  async function requestStartGame(selectedMode: GameMode) {
    if (selectedMode === 'daily') {
      const y = currentDailyDate.getFullYear();
      const m = currentDailyDate.getMonth() + 1;
      const d = currentDailyDate.getDate();
      return apiRequest(`/api/board/date/${y}/${m}/${d}`);
    } else {
      return apiRequest('/api/board/random');
    }
  }

  async function requestSubmitGuess(boardId: string, gridValues: (number | null)[][]) {
    return apiRequest('/api/board/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ board_id: boardId, grid: gridValues })
    });
  }

  async function requestSolution(boardId: string) {
    return apiRequest(`/api/board/${boardId}/solution`);
  }

  // ---------------------------------------------------------------------------
  // Lifecycle
  // Purpose: Initialize and clean up the component.
  // Contains: onMount, restore/start logic, event listeners, cleanup.
  // Guideline: Lifecycle should coordinate setup, not hold detailed game rules.
  // ---------------------------------------------------------------------------
  onMount(() => {
    restoreGameState();
    window.addEventListener('keydown', handlePhysicalKey);
    mounted = true;

    return () => {
      window.removeEventListener('keydown', handlePhysicalKey);
      if (timerInterval) clearInterval(timerInterval);
    };
  });

  // ---------------------------------------------------------------------------
  // Mode & Reset
  // Purpose: Switch modes and return the game to a clean state.
  // Contains: toggleMode, handleModeChange, resetState, startNewPracticeGame.
  // Guideline: Reset all session-specific state together.
  // ---------------------------------------------------------------------------
  function toggleMode(newMode: GameMode) {
    if (timerInterval) clearInterval(timerInterval);
    mode = newMode;
    restoreGameState();
  }

  function goToPreviousDay() {
    if (timerInterval) clearInterval(timerInterval);
    const prev = new Date(currentDailyDate);
    prev.setDate(prev.getDate() - 1);
    currentDailyDate = prev;
    restoreGameState();
  }

  function goToNextDay() {
    const today = new Date();
    if (currentDailyDate.toDateString() === today.toDateString()) return;
    
    if (timerInterval) clearInterval(timerInterval);
    const next = new Date(currentDailyDate);
    next.setDate(next.getDate() + 1);
    currentDailyDate = next;
    restoreGameState();
  }



  function resetState() {
    session = null;
    selectedCell = null;
    if (timerInterval) clearInterval(timerInterval);
  }

  async function handleNewPracticeGame() {
    resetState();
    try {
      const boardData = await requestStartGame('practice');
      initSession(boardData);
    } catch (err) {
      console.error(err);
    }
  }

  // ---------------------------------------------------------------------------
  // Game Flow
  // Purpose: Control start -> input -> submit -> reveal -> win/loss.
  // Contains: startGame, submitGuess, handleWin, handleLoss, endGame.
  // Guideline: Keep this section in the order the player experiences the game.
  // ---------------------------------------------------------------------------
  async function startGame(selectedMode: GameMode) {
    resetState();
    isLoadingBoard = true;
    boardLoadError = null;
    try {
      const boardData = await requestStartGame(selectedMode);
      initSession(boardData);
    } catch (err: any) {
      console.error(err);
      boardLoadError = "Unable to connect to board server. Please tap retry below.";
    } finally {
      isLoadingBoard = false;
    }
  }

  function initSession(boardData: any) {
    const puzzle = boardData.puzzle;
    const sessionGrid: Cell[][] = [];
    for (let r = 0; r < 5; r++) {
      const row: Cell[] = [];
      for (let c = 0; c < 5; c++) {
        row.push({
          val: puzzle[r][c],
          isClue: puzzle[r][c] !== null,
          userVar: null,
          userOffset: 0
        });
      }
      sessionGrid.push(row);
    }

    const seed = Math.floor(Math.random() * 1000000);
    session = {
      seed,
      startSeed: seed,
      sessionToken: Math.random().toString(36).substring(2),
      status: 'typing',
      grid: sessionGrid,
      startPuzzle: puzzle,
      boardId: boardData.board_id || String(seed),
      difficulty: boardData.difficulty || 'Easy',
      magicSum: 34,
      solveTime: 0,
      showAnswer: false,
      solution: null,
      varValues: { x: null, y: null, z: null }
    };

    saveGameState();

    timerInterval = setInterval(() => {
      if (session && session.status === 'typing') {
        session.solveTime += 1;
        saveGameState();
      }
    }, 1000);
  }

  async function submitGuess() {
    if (!session) return;
    if (!ensureSessionIntegrity()) {
      showToast("Session integrity check failed. Restarting game.");
      startGame(mode);
      return;
    }

    let allFilled = true;
    for (let r = 0; r < 5; r++) {
      for (let c = 0; c < 5; c++) {
        if (session.grid[r][c].val === null) allFilled = false;
      }
    }

    if (!allFilled) {
      showToast("⚠️ Some cells are still empty!");
      return;
    }

    session.status = 'checking';
    const gridValues = session.grid.map(row => row.map(cell => cell.val));
    try {
      const data = await requestSubmitGuess(session.boardId, gridValues);
      if (data.correct) {
        handleWin(data.magic_sum);
      } else {
        session.status = 'typing';
        showToast("❌ Check failed: " + (data.message || "Line sums mismatch. Try again!"));
      }
    } catch (err) {
      session.status = 'typing';
      console.error(err);
      showToast("⚠️ Server error verifying solution.");
    }
  }

  function handleWin(magicSum: number) {
    if (!session) return;
    session.status = 'won';
    session.magicSum = magicSum;
    if (timerInterval) clearInterval(timerInterval);
    saveGameState();
    updateStats(true, session.solveTime);
  }

  async function toggleShowAnswer() {
    if (!session) return;
    if (!session.showAnswer) {
      if (!session.solution) {
        try {
          const data = await requestSolution(session.boardId);
          session.solution = data.solution;
        } catch (err) {
          console.error(err);
          showToast("Failed to load solution from server.");
          return;
        }
      }
      session.showAnswer = true;
    } else {
      session.showAnswer = false;
    }
    saveGameState();
  }

  // ---------------------------------------------------------------------------
  // Persistence
  // Purpose: Save and restore unfinished games.
  // Contains: saveGameState, restoreGameState, applySavedState, consistency guards.
  // Guideline: Persist only what is needed to rebuild the game accurately.
  // ---------------------------------------------------------------------------
  function saveGameState() {
    if (!session) return;
    session.variablesMode = variablesMode;
    const key = mode === 'daily' ? todayKey() : PRACTICE_STATE_KEY;
    storage.set(key, JSON.stringify(session));
  }

  async function restoreGameState() {
    const key = mode === 'daily' ? todayKey() : PRACTICE_STATE_KEY;
    const savedData = storage.get(key);
    let loadedSession = null;
    if (savedData) {
      try {
        loadedSession = JSON.parse(savedData);
      } catch (e) {
        console.error("Failed to parse saved session:", e);
      }
    }

    if (loadedSession) {
      session = loadedSession;
      
      // Auto-migrate old saves to support user variables:
      if (session) {
        variablesMode = session.variablesMode || false;
        
        if (!session.varValues) {
          session.varValues = { x: null, y: null, z: null };
        }
        if (!session.startPuzzle) {
          session.startPuzzle = session.grid.map(row => row.map(cell => cell.isClue ? cell.val : null));
        }
        for (let r = 0; r < 5; r++) {
          for (let c = 0; c < 5; c++) {
            const cell = session.grid[r][c] as any;
            if (cell.userFormula === undefined) {
              if (cell.userVar) {
                const sign = (cell.userOffset || 0) >= 0 ? '+' : '-';
                const absO = Math.abs(cell.userOffset || 0);
                cell.userFormula = cell.userOffset === 0 ? cell.userVar : `${cell.userVar}${sign}${absO}`;
              } else {
                cell.userFormula = null;
              }
            }
            delete cell.userVar;
            delete cell.userOffset;
          }
        }
      }

      if (timerInterval) clearInterval(timerInterval);
      if (session && session.status === 'typing') {
        timerInterval = setInterval(() => {
          if (session) {
            session.solveTime += 1;
            saveGameState();
          }
        }, 1000);
      }
    } else {
      startGame(mode);
    }
  }

  function ensureSessionIntegrity() {
    return session?.seed === session?.startSeed;
  }

  function createInitialCluesGrid(): Cell[][] {
    if (!session || !session.startPuzzle) return [];
    const initialGrid: Cell[][] = [];
    for (let r = 0; r < 5; r++) {
      const row: Cell[] = [];
      for (let c = 0; c < 5; c++) {
        const val = session.startPuzzle[r][c];
        row.push({
          val: val,
          isClue: val !== null,
          userFormula: null
        });
      }
      initialGrid.push(row);
    }
    return initialGrid;
  }

  function toggleVariablesMode(event: Event) {
    if (!session) return;
    const target = event.target as HTMLInputElement;
    const newValue = target.checked;
    
    const gridCopy = JSON.parse(JSON.stringify(session.grid));
    
    if (variablesMode) {
      session.variablesGrid = gridCopy;
    } else {
      session.normalGrid = gridCopy;
    }
    
    variablesMode = newValue;
    selectedCell = null;
    formulaInput = "";
    formulaError = "";
    formulaStatus = "";
    
    if (variablesMode) {
      if (session.variablesGrid) {
        session.grid = session.variablesGrid;
      } else {
        session.grid = createInitialCluesGrid();
      }
    } else {
      if (session.normalGrid) {
        session.grid = session.normalGrid;
      } else {
        session.grid = createInitialCluesGrid();
      }
    }
    
    saveGameState();
  }

  // ---------------------------------------------------------------------------
  // Input
  // Purpose: Handle virtual and physical player input.
  // Contains: handleKey, backspace, handlePhysicalKey, submit button behavior.
  // Guideline: Validate whether an action is allowed before changing state.
  // ---------------------------------------------------------------------------
  function handleKey(key: string) {
    if (!session || !inputAllowed() || !selectedCell) return;
    const { r, c } = selectedCell;
    const cell = session.grid[r][c];
    if (cell.isClue) return;

    if (variablesMode) {
      const lowerKey = key.toLowerCase();
      if (/^[1-9xyz+\-]$/.test(lowerKey)) {
        const currentFormula = cell.userFormula || "";
        const newFormula = currentFormula + lowerKey;
        validateAndApplyFormula(newFormula);
      }
    } else {
      const val = parseInt(key);
      if (val >= 1 && val <= 9) {
        cell.val = val;
        saveGameState();
      }
    }
  }

  function backspace() {
    if (!session || !inputAllowed() || !selectedCell) return;
    const { r, c } = selectedCell;
    const cell = session.grid[r][c];
    if (cell.isClue) return;

    if (variablesMode) {
      cell.userFormula = null;
      formulaInput = "";
      formulaError = "";
      formulaStatus = "";
    }
    cell.val = null;
    saveGameState();
  }

  function validateAndApplyFormula(val: string) {
    if (!session || !selectedCell) return;
    const { r, c } = selectedCell;
    const clean = val.trim();
    
    formulaInput = clean;
    
    if (clean === "") {
      session.grid[r][c].userFormula = null;
      session.grid[r][c].val = null;
      formulaError = "";
      formulaStatus = "Formula cleared.";
      saveGameState();
      return;
    }
    
    if (!/^[xyz0-9+\-\s]+$/i.test(clean)) {
      formulaError = "Only x, y, z, numbers, +, and - are allowed.";
      formulaStatus = "";
      return;
    }
    
    session.grid[r][c].userFormula = clean;
    
    const res = evaluateFormula(clean, session.varValues || { x: null, y: null, z: null });
    if (!res.valid) {
      formulaError = res.reason || "Invalid syntax.";
      formulaStatus = "";
      session.grid[r][c].val = null;
    } else {
      formulaError = "";
      if (res.resolved && res.value !== null && res.value !== undefined) {
        if (res.value < 1 || res.value > 9) {
          formulaError = `Out of bounds [1-9]: resolves to ${res.value}`;
          session.grid[r][c].val = null;
        } else {
          session.grid[r][c].val = res.value;
          formulaStatus = `Resolves to ${res.value}`;
        }
      } else {
        session.grid[r][c].val = null;
        formulaStatus = "Valid formula (unresolved).";
      }
    }
    saveGameState();
  }

  function recalculateGridValues() {
    if (!session) return;
    const varVals = session.varValues || { x: null, y: null, z: null };
    for (let r = 0; r < 5; r++) {
      for (let c = 0; c < 5; c++) {
        const cell = session.grid[r][c];
        if (cell.userFormula) {
          const res = evaluateFormula(cell.userFormula, varVals);
          if (res.valid && res.resolved && res.value !== null && res.value !== undefined) {
            cell.val = res.value;
          } else {
            cell.val = null;
          }
        }
      }
    }
  }

  function setVariableValue(vName: 'x' | 'y' | 'z', valueStr: string) {
    if (!session) return;
    if (!session.varValues) {
      session.varValues = { x: null, y: null, z: null };
    }
    
    if (valueStr === "") {
      session.varValues[vName] = null;
      recalculateGridValues();
      saveGameState();
      return;
    }
    
    const val = parseInt(valueStr);
    
    const tempVarValues = { ...session.varValues, [vName]: val };
    for (let r = 0; r < 5; r++) {
      for (let c = 0; c < 5; c++) {
        const cell = session.grid[r][c];
        if (cell.userFormula) {
          const res = evaluateFormula(cell.userFormula, tempVarValues);
          if (res.valid && res.resolved && res.value !== null && res.value !== undefined) {
            if (res.value < 1 || res.value > 9) {
              showToast(`⚠️ Invalid: Setting ${vName.toUpperCase()}=${val} forces cell (${r+1}, ${c+1}) [${cell.userFormula}] to ${res.value}, out of bounds [1-9]!`);
              return;
            }
          }
        }
      }
    }
    
    session.varValues[vName] = val;
    recalculateGridValues();
    saveGameState();
  }

  function handlePhysicalKey(event: KeyboardEvent) {
    if (!session || !inputAllowed()) return;
    
    const key = event.key.toLowerCase();
    if (variablesMode && /^[1-9xyz+\-]$/.test(key)) {
      handleKey(key);
    } else if (!variablesMode && event.key >= '1' && event.key <= '9') {
      handleKey(event.key);
    } else if (event.key === 'Backspace' || event.key === 'Delete') {
      backspace();
    } else if (event.key.startsWith('Arrow') && selectedCell) {
      event.preventDefault();
      let { r, c } = selectedCell;
      if (event.key === 'ArrowUp') r = Math.max(0, r - 1);
      else if (event.key === 'ArrowDown') r = Math.min(4, r + 1);
      else if (event.key === 'ArrowLeft') c = Math.max(0, c - 1);
      else if (event.key === 'ArrowRight') c = Math.min(4, c + 1);
      selectedCell = { r, c };
    }
  }

  function handleCellClick(r: number, c: number) {
    if (!session || !inputAllowed()) return;
    selectedCell = { r, c };
  }
</script>

<!--
  ---------------------------------------------------------------------------
  UI Markup
  Purpose: Render the visible game experience.
  Contains: loading state, menu, board/grid, messages, actions, keyboard.
  Guideline: Keep complex business logic out of the markup.
  ---------------------------------------------------------------------------
-->
{#if !mounted}
  <div class="game-loading">
    Loading...
  </div>
{:else}
  <div class="game-container">
    <header class="header">
      <div class="header-left">
        <h1>Summetry</h1>
        <div class="mode-toggle">
          <button class:active={mode === 'daily'} onclick={() => toggleMode('daily')}>📅 Daily</button>
          <button class:active={mode === 'practice'} onclick={() => toggleMode('practice')}>🔀 Practice</button>
        </div>
      </div>
      <div class="header-right">
        <button class="icon-btn" onclick={() => showHelp = true}>❓ Help</button>
        <button class="icon-btn" onclick={() => showStats = true}>📊 Stats</button>
      </div>
    </header>

    {#if session}
      <div class="puzzle-info">
        {#if mode === 'daily'}
          <div class="date-navigator" style="display: flex; align-items: center; justify-content: center; gap: 12px; margin-bottom: 12px; font-weight: 700; color: #f8fafc; font-size: 1rem; background: rgba(30, 41, 59, 0.4); padding: 8px 16px; border-radius: 10px; border: 1px solid rgba(255, 255, 255, 0.05); width: fit-content; margin-left: auto; margin-right: auto; user-select: none;">
            <button onclick={goToPreviousDay} class="date-nav-btn">◀</button>
            <span style="min-width: 170px; text-align: center;">📅 {currentDailyDate.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })}</span>
            <button onclick={goToNextDay} disabled={currentDailyDate.toDateString() === new Date().toDateString()} class="date-nav-btn next-btn">▶</button>
          </div>
        {/if}
        <div class="badge-row">
          <span class="info-badge">ID: {(session.boardId || '').slice(0, 8)}</span>
          <span class="info-badge uppercase {(session.difficulty || 'Easy').toLowerCase()}">{session.difficulty || 'Easy'}</span>
          {#if session.solveTime > 0}
            <span class="info-badge timer">⏱️ {Math.floor(session.solveTime / 60)}:{(session.solveTime % 60) < 10 ? '0' : ''}{session.solveTime % 60}</span>
          {/if}
        </div>
        <label class="variables-toggle-lbl" style="display: flex; align-items: center; gap: 8px; font-size: 0.9rem; font-weight: 600; color: #94a3b8; cursor: pointer; margin-top: 10px;">
          <input type="checkbox" checked={variablesMode} onchange={toggleVariablesMode} style="cursor: pointer;" />
          🧮 Enable Variables Mode
        </label>
        
        {#if variablesMode}
          <div class="variable-values-panel" style="display: flex; gap: 12px; margin-top: 12px; background: #0f172a; padding: 10px; border-radius: 6px; border: 1px solid #1e293b; align-items: center; justify-content: center; flex-wrap: wrap;">
            <span style="font-size: 0.85rem; font-weight: 600; color: #94a3b8;">Set Variable Values:</span>
            {#each ['x', 'y', 'z'] as vName}
              <div style="display: flex; align-items: center; gap: 6px;">
                <span style="font-weight: 700; color: #60a5fa; font-size: 0.9rem; text-transform: uppercase;">{vName} =</span>
                <select 
                  value={session.varValues?.[vName as 'x'|'y'|'z'] || ''} 
                  style="background: #1e293b; color: white; border: 1px solid #334155; padding: 4px 8px; border-radius: 4px; font-weight: 700; font-size: 0.9rem; cursor: pointer;"
                  onchange={(e) => setVariableValue(vName as 'x'|'y'|'z', (e.target as HTMLSelectElement).value)}
                >
                  <option value="">?</option>
                  {#each [1, 2, 3, 4, 5, 6, 7, 8, 9] as num}
                    <option value={num}>{num}</option>
                  {/each}
                </select>
              </div>
            {/each}
          </div>
        {/if}
      </div>

      <div class="board-wrapper">
        <div class="diag-guide top-left" class:match={getDiag1SumDetails().match}>
          {#each getDiag1SumDetails().parts as part}
            <span class="sum-part-{part.type}">{part.text}</span>
          {/each}
        </div>
        <div class="diag-guide top-right" class:match={getDiag2SumDetails().match}>
          {#each getDiag2SumDetails().parts as part}
            <span class="sum-part-{part.type}">{part.text}</span>
          {/each}
        </div>

        <div class="grid-layout">
          {#each session.grid as row, rIdx}
            <div class="grid-row">
              {#each row as cell, cIdx}
                <button 
                  class="grid-cell"
                  class:clue={cell.isClue}
                  class:selected={selectedCell?.r === rIdx && selectedCell?.c === cIdx}
                  class:variable={variablesMode && cell.userVar}
                  onclick={() => handleCellClick(rIdx, cIdx)}
                >
                  <span class="cell-main-text">
                    {cell.isClue ? cell.val : getCellVariableLabel(rIdx, cIdx, cell.val)}
                  </span>
                  {#if variablesMode && cell.userFormula && getCellVariableLabel(rIdx, cIdx, cell.val) !== cell.userFormula}
                    <span class="cell-sub-text">
                      {cell.userFormula}
                    </span>
                  {/if}
                </button>
              {/each}
              
              <div class="sum-guide row-guide" class:match={getRowSumDetails(rIdx).match}>
                {#each getRowSumDetails(rIdx).parts as part}
                  <span class="sum-part-{part.type}">{part.text}</span>
                {/each}
              </div>
            </div>
          {/each}

          <div class="grid-row col-sums-row">
            {#each [0, 1, 2, 3, 4] as cIdx}
              <div class="sum-guide col-guide" class:match={getColSumDetails(cIdx).match}>
                {#each getColSumDetails(cIdx).parts as part}
                  <span class="sum-part-{part.type}">{part.text}</span>
                {/each}
              </div>
            {/each}
          </div>
        </div>
      </div>

      <!-- Virtual Number Pad -->
      {#if selectedCell && session && session.status === 'typing'}
        <div class="virtual-keyboard" style="display: flex; flex-direction: column; gap: 8px;">
          <div class="keyboard-row" style="display: flex; gap: 6px; justify-content: center; width: 100%;">
            {#each [1, 2, 3, 4, 5, 6, 7, 8, 9] as digit}
              <button class="key-btn" style="flex: 1; min-width: 0;" onclick={() => handleKey(String(digit))}>{digit}</button>
            {/each}
            <button class="key-btn clear-btn" style="flex: 1; min-width: 0;" onclick={backspace}>✕</button>
          </div>
          {#if variablesMode}
            <div class="keyboard-row" style="display: flex; gap: 6px; justify-content: center; width: 100%;">
              {#each ['x', 'y', 'z', '+', '-'] as formulaChar}
                <button 
                  class="key-btn formula-key-btn" 
                  style="flex: 1; min-width: 0; background: rgba(59, 130, 246, 0.15); border-color: rgba(59, 130, 246, 0.25); color: #93c5fd;" 
                  onclick={() => handleKey(formulaChar)}
                >
                  {formulaChar}
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}

      <!-- Variable Assignment Panel -->
      {#if selectedCell && session && session.status === 'typing' && variablesMode && !session.grid[selectedCell.r][selectedCell.c].isClue}
        <div class="variable-assign-panel" style="display: flex; flex-direction: column; gap: 8px; background: rgba(30, 41, 59, 0.45); border: 1px solid rgba(255, 255, 255, 0.06); padding: 16px; border-radius: 16px; margin-top: 10px; margin-bottom: 15px;">
          <div style="font-size: 0.9rem; font-weight: 600; color: #94a3b8; text-align: center;">🧮 Formula for Cell ({selectedCell.r+1}, {selectedCell.c+1})</div>
          
          <input 
            type="text" 
            placeholder="e.g. x - y + 3" 
            bind:value={formulaInput} 
            oninput={() => validateAndApplyFormula(formulaInput)} 
            style="background: rgba(15, 23, 42, 0.6); color: #f8fafc; border: 1px solid rgba(255, 255, 255, 0.08); padding: 10px 14px; border-radius: 10px; font-weight: 600; font-size: 1rem; outline: none; width: 100%; box-sizing: border-box; transition: all 0.2s;"
            class="formula-input"
          />
          
          {#if formulaError}
            <div style="font-size: 0.8rem; font-weight: 500; color: #ef4444; margin-top: 2px;">⚠️ {formulaError}</div>
          {:else if formulaStatus}
            <div style="font-size: 0.8rem; font-weight: 500; color: #10b981; margin-top: 2px;">✅ {formulaStatus}</div>
          {/if}
        </div>
      {/if}

      <div class="controls-panel">
        {#if session.status === 'typing'}
          <button class="primary-btn check-btn" onclick={submitGuess}>✅ Check Solution</button>
          <button class="secondary-btn" onclick={toggleShowAnswer}>
            {session.showAnswer ? '👁️ Hide Answer' : '👁️ Show Answer'}
          </button>
        {/if}

        {#if mode === 'practice'}
          <button class="secondary-btn" onclick={handleNewPracticeGame}>
            🔀 New Practice Game
          </button>
        {/if}
      </div>

      {#if session.showAnswer && session.solution}
        <div class="solution-box">
          <h3>💡 Solution Matrix:</h3>
          <div class="solution-grid">
            {#each session.solution as solRow}
              <div class="solution-row">
                {#each solRow as num}
                  <span class="solution-cell">{num}</span>
                {/each}
              </div>
            {/each}
          </div>
        </div>
      {/if}

      {#if session.status === 'won'}
        <ShareSummary 
          puzzle={session.grid.map(r => r.map(c => c.val))}
          boardId={session.boardId}
          solveTime={session.solveTime}
          magicSum={session.magicSum}
          difficulty={session.difficulty}
        />
      {/if}


    {:else if isLoadingBoard}
      <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 60px 20px; color: #94a3b8; gap: 12px;">
        <div style="font-size: 2.2rem;">⏳</div>
        <div style="font-weight: 600; font-size: 1.1rem;">Loading Board...</div>
      </div>
    {:else if boardLoadError}
      <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 40px 20px; background: rgba(30, 41, 59, 0.45); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 16px; margin: 30px auto; max-width: 450px; gap: 16px; text-align: center;">
        <div style="font-size: 1rem; font-weight: 600; color: #fca5a5;">⚠️ {boardLoadError}</div>
        <button 
          onclick={() => startGame(mode)} 
          style="padding: 10px 24px; background: #2563eb; color: white; border: none; border-radius: 8px; font-size: 0.95rem; font-weight: 700; cursor: pointer; transition: all 0.2s;"
        >
          🔄 Retry Loading Board
        </button>
      </div>
    {/if}

    {#if showHelp}
      <HelpModal onclick={() => showHelp = false} on:close={() => showHelp = false} />
    {/if}
    {#if showStats}
      <StatsModal onclick={() => showStats = false} on:close={() => showStats = false} />
    {/if}

    {#if toastMessage}
      <div class="toast-notification">
        {toastMessage}
      </div>
    {/if}
  </div>
{/if}

<style>
  @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&display=swap');

  .toast-notification {
    position: fixed;
    top: 24px;
    left: 50%;
    transform: translateX(-50%);
    background: #0f172a;
    color: #f8fafc;
    border: 1.5px solid #38bdf8;
    padding: 12px 24px;
    border-radius: 12px;
    box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.5);
    z-index: 10000;
    font-weight: 600;
    font-size: 0.95rem;
    text-align: center;
    max-width: 90vw;
    width: 320px;
    box-sizing: border-box;
    font-family: 'Outfit', sans-serif;
  }

  .date-nav-btn {
    background: none;
    border: none;
    color: #60a5fa;
    cursor: pointer;
    font-size: 1.1rem;
    font-weight: bold;
    padding: 4px 8px;
    transition: opacity 0.15s;
  }

  .date-nav-btn:hover:not(:disabled) {
    opacity: 0.7;
  }

  .date-nav-btn:disabled {
    color: #475569;
    cursor: not-allowed;
  }




  /*
    ---------------------------------------------------------------------------
    Styling
    Purpose: Define layout, colors, animations, responsive behavior, and states.
    Contains: scoped classes, CSS variables, dark mode, grid, keyboard, buttons.
    ---------------------------------------------------------------------------
  */
  .game-loading {
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 50vh;
    color: #94a3b8;
    font-size: 1.2rem;
    font-family: 'Outfit', system-ui, -apple-system, sans-serif;
  }

  .game-container {
    max-width: 500px;
    margin: 0 auto;
    padding: 24px 16px;
    color: #f8fafc;
    font-family: 'Outfit', system-ui, -apple-system, sans-serif;
  }

  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;
  }

  .header h1 {
    margin: 0 0 6px 0;
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: -0.5px;
    background: linear-gradient(135deg, #f8fafc 0%, #cbd5e1 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }

  .mode-toggle {
    display: flex;
    background: rgba(30, 41, 59, 0.7);
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 12px;
    padding: 3px;
    width: fit-content;
  }

  .mode-toggle button {
    background: none;
    border: none;
    color: #94a3b8;
    padding: 6px 14px;
    border-radius: 9px;
    font-size: 0.85rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .mode-toggle button.active {
    background: rgba(59, 130, 246, 0.85);
    color: white;
    box-shadow: 0 2px 8px rgba(59, 130, 246, 0.3);
  }

  .icon-btn {
    background: rgba(30, 41, 59, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.06);
    color: #e2e8f0;
    padding: 8px 16px;
    border-radius: 10px;
    font-size: 0.85rem;
    font-weight: 600;
    cursor: pointer;
    margin-left: 8px;
    transition: all 0.2s ease;
  }

  .icon-btn:hover {
    background: rgba(51, 65, 85, 0.8);
    border-color: rgba(255, 255, 255, 0.15);
    transform: translateY(-1px);
  }

  .puzzle-info {
    margin-bottom: 20px;
  }

  .badge-row {
    display: flex;
    gap: 8px;
  }

  .info-badge {
    background: rgba(30, 41, 59, 0.5);
    color: #94a3b8;
    border-radius: 8px;
    padding: 4px 12px;
    font-size: 0.8rem;
    font-weight: 600;
    font-family: monospace;
    border: 1px solid rgba(255, 255, 255, 0.04);
  }

  .info-badge.uppercase {
    text-transform: uppercase;
  }

  .info-badge.easy {
    background: rgba(6, 95, 70, 0.25);
    color: #a7f3d0;
    border-color: rgba(52, 211, 153, 0.2);
  }

  .info-badge.medium {
    background: rgba(120, 53, 15, 0.25);
    color: #fef3c7;
    border-color: rgba(245, 158, 11, 0.2);
  }

  .info-badge.hard {
    background: rgba(127, 29, 29, 0.25);
    color: #fee2e2;
    border-color: rgba(239, 68, 68, 0.2);
  }

  .board-wrapper {
    position: relative;
    background: rgba(15, 23, 42, 0.5);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 24px;
    padding: 24px;
    margin-bottom: 24px;
    box-shadow: 0 20px 50px -12px rgba(0, 0, 0, 0.5);
  }

  .grid-layout {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .grid-row {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .grid-cell {
    position: relative;
    width: 56px;
    height: 56px;
    background: rgba(30, 41, 59, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.06);
    color: #f8fafc;
    border-radius: 12px;
    font-size: 1.5rem;
    font-weight: 700;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    outline: none;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
    box-shadow: inset 0 1px 2px rgba(255, 255, 255, 0.03);
  }

  .grid-cell:hover:not(.clue) {
    background: rgba(51, 65, 85, 0.7);
    border-color: rgba(255, 255, 255, 0.15);
    transform: translateY(-1px);
  }

  .grid-cell.clue {
    background: rgba(15, 23, 42, 0.85);
    border-color: rgba(255, 255, 255, 0.02);
    color: #475569;
    font-weight: 500;
    cursor: not-allowed;
    box-shadow: none;
  }

  .grid-cell.selected {
    border-color: #06b6d4 !important;
    box-shadow: 0 0 15px rgba(6, 182, 212, 0.35) !important;
    background: rgba(30, 41, 59, 0.9);
  }

  /* Interactive Variables Styling */
  .grid-cell.variable {
    background: rgba(13, 148, 136, 0.12) !important;
    border-color: rgba(13, 148, 136, 0.35) !important;
  }

  .grid-cell.variable.selected {
    background: rgba(13, 148, 136, 0.22) !important;
    border-color: #0ea5e9 !important;
    box-shadow: 0 0 15px rgba(14, 165, 233, 0.3) !important;
  }

  .cell-sub-text {
    position: absolute;
    bottom: 2px;
    right: 4px;
    font-size: 0.65rem;
    color: #06b6d4;
    font-weight: 700;
    pointer-events: none;
    opacity: 0.8;
  }

  .sum-guide {
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.85rem;
    color: #64748b;
    font-weight: 700;
    transition: all 0.3s ease;
  }

  .row-guide {
    width: 32px;
    height: 56px;
  }

  .col-sums-row {
    margin-top: 8px;
  }

  .col-guide {
    width: 56px;
    height: 32px;
  }

  .sum-guide.match {
    color: #10b981 !important;
    text-shadow: 0 0 10px rgba(16, 185, 129, 0.4);
    font-weight: 800;
    font-size: 1.05rem;
  }

  .diag-guide {
    position: absolute;
    font-size: 0.8rem;
    font-weight: 700;
    color: #64748b;
    transition: all 0.3s ease;
  }

  .diag-guide.top-left {
    top: 4px;
    left: 4px;
  }

  .diag-guide.top-right {
    top: 4px;
    right: 4px;
  }

  .diag-guide.match {
    color: #10b981 !important;
    text-shadow: 0 0 10px rgba(16, 185, 129, 0.4);
    font-weight: 800;
  }

  .controls-panel {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 24px;
  }

  button.primary-btn {
    background: linear-gradient(135deg, #0ea5e9 0%, #2563eb 100%);
    color: white;
    font-weight: 700;
    border: none;
    border-radius: 12px;
    padding: 14px;
    cursor: pointer;
    font-size: 1rem;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.35);
    transition: all 0.2s ease;
  }

  button.primary-btn:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(37, 99, 235, 0.5);
  }

  button.secondary-btn {
    background: rgba(30, 41, 59, 0.5);
    color: #f1f5f9;
    font-weight: 600;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 12px;
    cursor: pointer;
    font-size: 0.9rem;
    transition: all 0.2s ease;
  }

  button.secondary-btn:hover {
    background: rgba(51, 65, 85, 0.7);
    border-color: rgba(255, 255, 255, 0.15);
  }

  .solution-box {
    background: rgba(30, 41, 59, 0.4);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 16px;
    padding: 18px;
    margin-top: 20px;
  }

  .solution-box h3 {
    margin: 0 0 12px 0;
    font-size: 1rem;
    color: #38bdf8;
  }

  .solution-grid {
    display: flex;
    flex-direction: column;
    gap: 6px;
    align-items: center;
  }

  .solution-row {
    display: flex;
    gap: 6px;
  }

  .solution-cell {
    width: 34px;
    height: 34px;
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid rgba(255, 255, 255, 0.05);
    color: #10b981;
    font-weight: 700;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .virtual-keyboard {
    display: flex;
    gap: 6px;
    justify-content: center;
    margin-top: 16px;
    background: rgba(30, 41, 59, 0.4);
    backdrop-filter: blur(8px);
    padding: 12px;
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.06);
    margin-bottom: 20px;
  }

  .key-btn {
    flex: 1;
    height: 42px;
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid rgba(255, 255, 255, 0.05);
    color: #f1f5f9;
    font-weight: 700;
    border-radius: 8px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: all 0.15s ease;
  }

  .key-btn:hover {
    background: rgba(51, 65, 85, 0.7);
    border-color: rgba(255, 255, 255, 0.15);
  }

  .key-btn.clear-btn {
    background: rgba(239, 68, 68, 0.2);
    border-color: rgba(239, 68, 68, 0.3);
    color: #fecaca;
  }

  .key-btn.clear-btn:hover {
    background: rgba(239, 68, 68, 0.45);
    border-color: rgba(239, 68, 68, 0.6);
  }

  .sum-part-digit {
    color: #94a3b8;
  }
  
  .sum-part-var {
    color: #60a5fa;
    font-weight: 800;
  }
  
  .sum-part-op {
    color: #64748b;
  }
</style>
