function localDateIso(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function addDaysIso(isoDate, delta) {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  dt.setDate(dt.getDate() + delta);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

function fitPantryApp() {
  return {
    // Navigation & Global UI
    tab: "today",
    foodSubtab: "products",
    shopSubtab: "list",
    fitSubtab: "workouts",
    theme: "light",
    toast: { show: false, message: "", isError: false, timer: null },

    // Auth / PIN
    pinLocked: false,
    pinEnabled: false,
    pinInput: "",
    pinError: "",

    // Today
    selectedDate: localDateIso(0),
    dayData: {
      targets: { kcal: 2600, protein: 170, fat: 75, carbs: 310 },
      eaten: { kcal: 0, protein: 0, fat: 0, carbs: 0 },
      remaining: { kcal: 2600, protein: 170, fat: 75, carbs: 310 },
      meals: [],
      supplements: [],
    },

    // Products & Recipes
    categories: [
      "Warzywa i owoce",
      "Mięso i ryby",
      "Nabiał",
      "Pieczywo",
      "Produkty suche",
      "Tłuszcze i dodatki",
      "Inne",
    ],
    macroRoles: [
      { value: "protein", label: "Białko (mięso/ryby/jaja)" },
      { value: "dairy_protein", label: "Nabiał białkowy (skyr/twaróg)" },
      { value: "carb", label: "Węglowodany (ryż/płatki/pieczywo)" },
      { value: "fat", label: "Tłuszcze (oliwa/orzechy/masło)" },
      { value: "veggie", label: "Warzywo" },
      { value: "fruit", label: "Owoc" },
      { value: "mixed", label: "Mieszany" },
      { value: "seasoning", label: "Dodatek / przyprawa" },
    ],
    mealSlots: ["Śniadanie", "Obiad", "Kolacja", "Przekąska", "Inne"],
    multipliers: [0, 0.5, 1, 1.5, 2, 3, 4],
    eatMultipliers: [0.5, 1, 1.5, 2, 3, 4],

    allProducts: [],
    products: [],
    recentProducts: [],
    productQuery: "",
    productCategory: "",
    recipes: [],
    recipeScaleMap: {},

    // Shopping & Pantry
    shoppingItems: [],
    pantryItems: [],
    shopGenFrom: localDateIso(0),
    shopGenTo: localDateIso(1),
    shopGenSubtractPantry: true,
    shopManual: { name: "", quantity_label: "1 szt.", category: "Inne" },

    // Workouts & Weight
    workouts: [],
    weekSummary: { completed: 0, goal: 5 },
    exerciseNames: [],
    selectedProgressExercise: "",
    progressMetric: "est_1rm",
    exerciseProgressPoints: [],

    weightRange: "30",
    weightStats: { points: [], latest_weight: null, latest_ma7: null, wow_ma_delta: null, total_entries: 0 },
    weightForm: { log_date: localDateIso(0), weight_kg: "", notes: "" },

    // Modals
    modals: {
      addMeal: false,
      copyYesterday: false,
      productForm: false,
      offSearch: false,
      recipeForm: false,
      pantryAdd: false,
      pantryEdit: false,
      suggestions: false,
      workoutForm: false,
      settings: false,
    },

    // Add Meal modal state
    mealFormTab: "product",
    mealSearch: "",
    mealSlot: "Obiad",
    selectedMealProduct: null,
    mealAmountMode: "grams",
    mealGrams: 150,
    mealUnits: 1,
    selectedMealRecipe: null,
    mealCookServings: 1,
    mealEatServings: 1,
    mealDeductPantry: true,

    // Copy Yesterday modal
    yesterdayMeals: [],
    copyDeductPantry: false,

    // Product CRUD form
    editingProductId: null,
    productForm: {
      name: "",
      category: "Inne",
      kcal_per_100g: 100,
      protein_per_100g: 10,
      fat_per_100g: 3,
      carbs_per_100g: 10,
      macro_role: "mixed",
      unit_name: "",
      unit_grams: "",
      ean: "",
      source: "custom",
    },

    // Open Food Facts & Scanner
    offQuery: "",
    offEan: "",
    offResults: [],
    offLoading: false,
    offPreviewOpen: false,
    offPreview: {
      name: "",
      category: "Inne",
      macro_role: "mixed",
      kcal_per_100g: 0,
      protein_per_100g: 0,
      fat_per_100g: 0,
      carbs_per_100g: 0,
      unit_name: "",
      unit_grams: "",
      ean: "",
    },
    scannerActive: false,
    scannerError: "",

    // Recipe CRUD form
    editingRecipeId: null,
    recipeForm: { name: "", notes: "", base_servings: 1, ingredients: [] },
    recipeIngSearch: "",

    // Pantry add/edit
    pantrySearch: "",
    pantryForm: { product_id: null, product_name: "", quantity_grams: 200, always_in_stock: false, use_soon: false },
    editingPantryItem: { id: null, name: "", quantity_grams: 0, always_in_stock: false, use_soon: false },

    // Suggestions ("Co zjeść z lodówki?")
    suggMode: "remaining_today",
    suggTab: "recipes",
    suggTargetKcal: 650,
    suggMinProtein: 40,
    suggLoading: false,
    suggData: { targets: {}, recipes: [], plates: [], ai_enabled: false },
    aiLoading: false,
    aiRecipes: [],

    // Workout Form
    workoutForm: {
      workout_date: localDateIso(0),
      activity_type: "gym",
      custom_type_name: "",
      duration_min: 60,
      distance_m: 1500,
      difficulty: "",
      notes: "",
      exercises: [{ exercise_name: "", sets: [{ reps: 8, weight_kg: 60 }], lastHint: null }],
    },

    // Settings
    settingsForm: {
      target_kcal: 2600,
      target_protein: 170,
      target_fat: 75,
      target_carbs: 310,
      weekly_workout_goal: 5,
      ai_api_key: "",
      ai_model: "gemini-2.5-flash",
      ai_key_configured: false,
      ai_key_masked: "",
      pin_enabled: false,
    },
    macroInputMode: "grams",
    macroPct: { protein: 26, fat: 26, carbs: 48 },
    newSupp: { name: "", dose: "" },
    allSupplements: [],
    pinSetupValue: "",

    async init() {
      this.initTheme();
      this.registerServiceWorker();
      FitAPI.setUnauthorizedHandler(() => {
        this.pinLocked = true;
        this.pinEnabled = true;
      });

      try {
        const status = await FitAPI.get("/api/auth/status");
        this.pinEnabled = status.pin_enabled;
        if (status.pin_enabled && !status.authenticated) {
          this.pinLocked = true;
          return;
        }
      } catch (e) {
        this.notify("Błąd połączenia z serwerem", true);
      }

      await this.loadInitialData();
    },

    initTheme() {
      try {
        const saved = localStorage.getItem("fitpantry_theme");
        this.theme = saved === "dark" ? "dark" : "light";
      } catch {
        this.theme = "light";
      }
      this.applyTheme();
    },

    applyTheme() {
      document.documentElement.dataset.theme = this.theme;
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.setAttribute("content", this.theme === "dark" ? "#0b0f14" : "#f4f7f9");
    },

    toggleTheme() {
      this.theme = this.theme === "dark" ? "light" : "dark";
      try {
        localStorage.setItem("fitpantry_theme", this.theme);
      } catch {}
      this.applyTheme();
      if (this.tab === "fitness") {
        if (this.fitSubtab === "weight") FitCharts.renderWeightChart("weightChart", this.weightStats.points);
        else if (this.selectedProgressExercise) FitCharts.renderExerciseChart("exerciseChart", this.exerciseProgressPoints, this.progressMetric);
      }
    },

    registerServiceWorker() {
      if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
      }
    },

    async loadInitialData() {
      await Promise.all([
        this.loadDay(),
        this.loadProducts(),
        this.loadRecentProducts(),
        this.loadRecipes(),
        this.loadPantry(),
        this.loadShopping(),
        this.loadSettings(),
      ]);
    },

    notify(message, isError = false) {
      if (this.toast.timer) clearTimeout(this.toast.timer);
      this.toast.message = message;
      this.toast.isError = isError;
      this.toast.show = true;
      this.toast.timer = setTimeout(() => {
        this.toast.show = false;
      }, 3000);
    },

    // === PIN AUTH ===
    pressPinDigit(d) {
      if (this.pinInput.length >= 4) return;
      this.pinInput += String(d);
      this.pinError = "";
      if (this.pinInput.length === 4) {
        this.submitPinUnlock();
      }
    },

    backspacePin() {
      this.pinInput = this.pinInput.slice(0, -1);
      this.pinError = "";
    },

    async submitPinUnlock() {
      try {
        const res = await FitAPI.post("/api/auth/verify", { pin: this.pinInput });
        FitAPI.setToken(res.token);
        this.pinLocked = false;
        this.pinInput = "";
        this.pinError = "";
        await this.loadInitialData();
      } catch {
        this.pinError = "Nieprawidłowy PIN";
        this.pinInput = "";
      }
    },

    lockNow() {
      if (!this.pinEnabled) return;
      FitAPI.clearToken();
      this.modals.settings = false;
      this.pinLocked = true;
      this.pinInput = "";
      this.notify("Aplikacja zablokowana");
    },

    // === NAVIGATION ===
    async switchTab(name) {
      this.tab = name;
      if (name === "today") await this.loadDay();
      if (name === "food") {
        await Promise.all([this.loadProducts(), this.loadRecipes()]);
      }
      if (name === "shopping") {
        await Promise.all([this.loadShopping(), this.loadPantry()]);
      }
      if (name === "fitness") {
        await Promise.all([this.loadWorkouts(), this.loadExerciseNames(), this.loadWeight()]);
      }
    },

    // === TODAY & MEALS ===
    formatDateHeading(iso) {
      const today = localDateIso(0);
      const yest = localDateIso(-1);
      const tom = localDateIso(1);
      if (iso === today) return `Dziś · ${iso}`;
      if (iso === yest) return `Wczoraj · ${iso}`;
      if (iso === tom) return `Jutro · ${iso}`;
      return iso;
    },

    async shiftDate(delta) {
      this.selectedDate = addDaysIso(this.selectedDate, delta);
      await this.loadDay();
    },

    async goToday() {
      this.selectedDate = localDateIso(0);
      await this.loadDay();
    },

    async selectDateIso(iso) {
      this.selectedDate = iso;
      await this.loadDay();
    },

    weekDays() {
      const [y, m, d] = this.selectedDate.split("-").map(Number);
      const dt = new Date(y, m - 1, d);
      const dayOfWeek = (dt.getDay() + 6) % 7; // Mon=0..Sun=6
      const monday = new Date(y, m - 1, d - dayOfWeek);
      const labels = ["Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"];
      const todayIso = localDateIso(0);
      const out = [];
      for (let i = 0; i < 7; i++) {
        const cur = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i);
        const iso = `${cur.getFullYear()}-${String(cur.getMonth() + 1).padStart(2, "0")}-${String(cur.getDate()).padStart(2, "0")}`;
        out.push({
          iso,
          label: labels[i],
          dayNum: cur.getDate(),
          isToday: iso === todayIso,
          isSelected: iso === this.selectedDate,
        });
      }
      return out;
    },

    weekMonthLabel() {
      const [y, m] = this.selectedDate.split("-").map(Number);
      const months = [
        "Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec",
        "Lipiec", "Sierpień", "Wrzesień", "Październik", "Listopad", "Grudzień",
      ];
      return `${months[(m || 1) - 1]} ${y}`;
    },

    kcalRingOffset() {
      const circ = 289.0; // 2 * pi * 46
      const p = this.pct(this.dayData.eaten.kcal, this.dayData.targets.kcal) / 100;
      return Math.round(circ * (1 - p) * 10) / 10;
    },

    slotKcal(slot) {
      return Math.round(this.mealsBySlot(slot).reduce((sum, m) => sum + Number(m.kcal || 0), 0));
    },

    slotIcon(slot) {
      const map = {
        "Śniadanie": "🌅",
        "Obiad": "🍽️",
        "Kolacja": "🌙",
        "Przekąska": "🍏",
        "Inne": "✨",
      };
      return map[slot] || "🍴";
    },

    async loadDay() {
      try {
        this.dayData = await FitAPI.get(`/api/meals/day?log_date=${this.selectedDate}`);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    pct(val, target) {
      if (!target || target <= 0) return 0;
      return Math.min(100, Math.round((val / target) * 100));
    },

    mealsBySlot(slot) {
      return (this.dayData.meals || []).filter((m) => m.meal_slot === slot);
    },

    openAddMealModal(presetSlot = null) {
      this.mealSlot = presetSlot || this.guessMealSlot();
      this.mealFormTab = "product";
      this.mealSearch = "";
      this.selectedMealProduct = null;
      this.selectedMealRecipe = null;
      this.mealAmountMode = "grams";
      this.mealGrams = 150;
      this.mealUnits = 1;
      this.mealCookServings = 1;
      this.mealEatServings = 1;
      this.mealDeductPantry = true;
      this.modals.addMeal = true;
    },

    guessMealSlot() {
      const h = new Date().getHours();
      if (h < 11) return "Śniadanie";
      if (h < 16) return "Obiad";
      if (h < 19) return "Przekąska";
      return "Kolacja";
    },

    selectProductForMeal(p) {
      this.selectedMealProduct = p;
      this.mealFormTab = "product";
      if (p.unit_name && p.unit_grams) {
        this.mealAmountMode = "units";
        this.mealUnits = 1;
        this.mealGrams = p.unit_grams;
      } else {
        this.mealAmountMode = "grams";
        this.mealGrams = 100;
      }
      this.mealCookServings = 1;
      this.mealEatServings = 1;
    },

    openAddRecipeToToday(rec) {
      this.mealSlot = this.guessMealSlot();
      this.mealFormTab = "recipe";
      this.selectedMealRecipe = rec;
      const preset = this.recipeScaleMap[rec.id] || 1;
      this.mealCookServings = preset;
      this.mealEatServings = 1;
      this.mealDeductPantry = true;
      this.modals.addMeal = true;
    },

    computedMealGrams() {
      if (!this.selectedMealProduct) return 0;
      if (this.mealAmountMode === "units" && this.selectedMealProduct.unit_grams) {
        return Math.round(Number(this.mealUnits || 0) * Number(this.selectedMealProduct.unit_grams) * 10) / 10;
      }
      return Number(this.mealGrams || 0);
    },

    previewMealMacros() {
      if (this.mealFormTab === "product" && this.selectedMealProduct) {
        const g = this.computedMealGrams() * Number(this.mealEatServings || 1);
        const f = g / 100;
        const p = this.selectedMealProduct;
        return {
          kcal: Math.round(p.kcal_per_100g * f),
          protein: Math.round(p.protein_per_100g * f * 10) / 10,
          fat: Math.round(p.fat_per_100g * f * 10) / 10,
          carbs: Math.round(p.carbs_per_100g * f * 10) / 10,
        };
      }
      if (this.mealFormTab === "recipe" && this.selectedMealRecipe) {
        const m = this.selectedMealRecipe.macros_per_serving;
        const e = Number(this.mealEatServings || 1);
        return {
          kcal: Math.round(m.kcal * e),
          protein: Math.round(m.protein * e * 10) / 10,
          fat: Math.round(m.fat * e * 10) / 10,
          carbs: Math.round(m.carbs * e * 10) / 10,
        };
      }
      return { kcal: 0, protein: 0, fat: 0, carbs: 0 };
    },

    async submitMealLog() {
      try {
        if (this.mealFormTab === "product") {
          if (!this.selectedMealProduct) return this.notify("Wybierz produkt", true);
          const grams = this.computedMealGrams();
          if (grams <= 0) return this.notify("Podaj poprawną gramaturę", true);
          await FitAPI.post("/api/meals", {
            log_date: this.selectedDate,
            meal_slot: this.mealSlot,
            entry_type: "product",
            product_id: this.selectedMealProduct.id,
            grams,
            cook_servings: Number(this.mealCookServings),
            eat_servings: Number(this.mealEatServings),
            deduct_from_pantry: this.mealDeductPantry,
          });
        } else {
          if (!this.selectedMealRecipe) return this.notify("Wybierz przepis", true);
          await FitAPI.post("/api/meals", {
            log_date: this.selectedDate,
            meal_slot: this.mealSlot,
            entry_type: "recipe",
            recipe_id: this.selectedMealRecipe.id,
            cook_servings: Number(this.mealCookServings),
            eat_servings: Number(this.mealEatServings),
            deduct_from_pantry: this.mealDeductPantry,
          });
        }
        this.modals.addMeal = false;
        this.notify("Dodano do dziennika");
        await Promise.all([this.loadDay(), this.loadRecentProducts(), this.loadPantry()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteMeal(mealId) {
      try {
        const res = await FitAPI.del(`/api/meals/${mealId}`);
        if (res.restored_pantry_items > 0) {
          this.notify("Usunięto i przywrócono gramy do lodówki");
        } else {
          this.notify("Usunięto wpis");
        }
        await Promise.all([this.loadDay(), this.loadPantry()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async openCopyYesterdayModal() {
      const yest = addDaysIso(this.selectedDate, -1);
      try {
        const data = await FitAPI.get(`/api/meals/day?log_date=${yest}`);
        this.yesterdayMeals = data.meals || [];
        this.copyDeductPantry = false;
        this.modals.copyYesterday = true;
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async copyFromYesterday(mealLogId = null) {
      const yest = addDaysIso(this.selectedDate, -1);
      try {
        const res = await FitAPI.post("/api/meals/copy", {
          source_date: yest,
          target_date: this.selectedDate,
          meal_log_id: mealLogId,
          deduct_from_pantry: this.copyDeductPantry,
        });
        if (res.copied > 0) {
          this.notify(`Skopiowano (${res.copied})`);
          if (!mealLogId) this.modals.copyYesterday = false;
          await Promise.all([this.loadDay(), this.loadPantry()]);
        } else {
          this.notify("Brak posiłków do skopiowania", true);
        }
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async toggleSupplement(sup) {
      try {
        const nextVal = !sup.taken;
        await FitAPI.post(`/api/meals/supplements/${sup.id}/toggle`, {
          log_date: this.selectedDate,
          taken: nextVal,
        });
        sup.taken = nextVal;
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    // === PRODUCTS ===
    async loadAllProducts() {
      this.allProducts = await FitAPI.get("/api/products?limit=500");
    },

    async loadProducts() {
      const params = new URLSearchParams();
      if (this.productQuery.trim()) params.set("q", this.productQuery.trim());
      if (this.productCategory) params.set("category", this.productCategory);
      params.set("limit", "500");
      this.products = await FitAPI.get(`/api/products?${params.toString()}`);
      if (!this.productQuery.trim() && !this.productCategory) {
        this.allProducts = this.products;
      } else if (!this.allProducts.length) {
        await this.loadAllProducts();
      }
    },

    async loadRecentProducts() {
      this.recentProducts = await FitAPI.get("/api/products?recent_only=true&limit=10");
    },

    filteredProductsForPicker(q) {
      const source = this.allProducts.length ? this.allProducts : this.products;
      const needle = (q || "").trim().toLowerCase();
      if (!needle) return source.slice(0, 25);
      return source.filter((p) => p.name.toLowerCase().includes(needle)).slice(0, 30);
    },

    openNewProductModal(prefill = null) {
      this.editingProductId = null;
      this.productForm = {
        name: prefill?.name || "",
        category: prefill?.category || "Inne",
        kcal_per_100g: prefill?.kcal_per_100g ?? 100,
        protein_per_100g: prefill?.protein_per_100g ?? 10,
        fat_per_100g: prefill?.fat_per_100g ?? 3,
        carbs_per_100g: prefill?.carbs_per_100g ?? 10,
        macro_role: prefill?.macro_role || "mixed",
        unit_name: prefill?.unit_name || "",
        unit_grams: prefill?.unit_grams || "",
        ean: prefill?.ean || "",
        source: prefill?.source || "custom",
      };
      this.modals.productForm = true;
    },

    openEditProductModal(p) {
      this.editingProductId = p.id;
      this.productForm = {
        name: p.name,
        category: p.category,
        kcal_per_100g: p.kcal_per_100g,
        protein_per_100g: p.protein_per_100g,
        fat_per_100g: p.fat_per_100g,
        carbs_per_100g: p.carbs_per_100g,
        macro_role: p.macro_role,
        unit_name: p.unit_name || "",
        unit_grams: p.unit_grams || "",
        ean: p.ean || "",
        source: p.source || "custom",
      };
      this.modals.productForm = true;
    },

    async saveProduct() {
      try {
        const body = {
          name: this.productForm.name.trim(),
          category: this.productForm.category,
          kcal_per_100g: Number(this.productForm.kcal_per_100g),
          protein_per_100g: Number(this.productForm.protein_per_100g),
          fat_per_100g: Number(this.productForm.fat_per_100g),
          carbs_per_100g: Number(this.productForm.carbs_per_100g),
          macro_role: this.productForm.macro_role,
          unit_name: this.productForm.unit_name ? this.productForm.unit_name.trim() : null,
          unit_grams: this.productForm.unit_grams ? Number(this.productForm.unit_grams) : null,
          ean: this.productForm.ean ? this.productForm.ean.trim() : null,
          source: this.productForm.source || "custom",
        };
        if (this.editingProductId) {
          await FitAPI.put(`/api/products/${this.editingProductId}`, body);
          this.notify("Zaktualizowano produkt");
        } else {
          await FitAPI.post("/api/products", body);
          this.notify("Zapisano produkt w bazie");
        }
        this.modals.productForm = false;
        this.modals.offSearch = false;
        this.offPreviewOpen = false;
        await Promise.all([this.loadAllProducts(), this.loadProducts()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteProduct(p) {
      if (!confirm(`Usunąć produkt „${p.name}” z bazy? Historia posiłków pozostanie nienaruszona.`)) return;
      try {
        await FitAPI.del(`/api/products/${p.id}`);
        this.notify("Usunięto produkt");
        await Promise.all([this.loadAllProducts(), this.loadProducts(), this.loadPantry(), this.loadRecipes()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    // === OPEN FOOD FACTS + BARCODE SCANNER ===
    openOffModal() {
      this.offQuery = "";
      this.offEan = "";
      this.offResults = [];
      this.offPreviewOpen = false;
      this.scannerError = "";
      this.scannerActive = false;
      this.modals.offSearch = true;
    },

    async closeOffModal() {
      await FitScanner.stop();
      this.scannerActive = false;
      this.modals.offSearch = false;
    },

    async searchOff(byEan = false) {
      this.offLoading = true;
      this.offPreviewOpen = false;
      try {
        const params = new URLSearchParams();
        if (byEan && this.offEan.trim()) params.set("ean", this.offEan.trim());
        else if (this.offQuery.trim()) params.set("q", this.offQuery.trim());
        else return;
        const res = await FitAPI.get(`/api/products/openfoodfacts/search?${params.toString()}`);
        this.offResults = res.results || [];
        if (this.offResults.length === 1 && byEan) {
          this.selectOffPreview(this.offResults[0]);
        } else if (this.offResults.length === 0) {
          this.notify("Nic nie znaleziono w Open Food Facts", true);
        }
      } catch (e) {
        this.notify(e.message, true);
      } finally {
        this.offLoading = false;
      }
    },

    selectOffPreview(item) {
      this.offPreview = { ...item, unit_name: "", unit_grams: "" };
      this.offPreviewOpen = true;
    },

    async saveOffPreview() {
      if (!this.offPreviewOpen) return;
      try {
        await FitAPI.post("/api/products", {
          name: this.offPreview.name,
          category: this.offPreview.category,
          kcal_per_100g: Number(this.offPreview.kcal_per_100g),
          protein_per_100g: Number(this.offPreview.protein_per_100g),
          fat_per_100g: Number(this.offPreview.fat_per_100g),
          carbs_per_100g: Number(this.offPreview.carbs_per_100g),
          macro_role: this.offPreview.macro_role,
          unit_name: this.offPreview.unit_name || null,
          unit_grams: this.offPreview.unit_grams ? Number(this.offPreview.unit_grams) : null,
          ean: this.offPreview.ean || null,
          source: "off",
        });
        this.notify("Zapisano produkt z bazy online!");
        this.offPreviewOpen = false;
        await this.closeOffModal();
        await Promise.all([this.loadAllProducts(), this.loadProducts()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async toggleScanner() {
      if (this.scannerActive) {
        await FitScanner.stop();
        this.scannerActive = false;
        return;
      }
      this.scannerError = "";
      this.scannerActive = true;
      await this.$nextTick();
      const ok = await FitScanner.start(
        "qr-reader",
        async (code) => {
          this.scannerActive = false;
          this.offEan = code;
          this.notify(`Zeskanowano EAN: ${code}`);
          await this.searchOff(true);
        },
        (errMsg) => {
          this.scannerActive = false;
          this.scannerError = errMsg;
        }
      );
      if (!ok) this.scannerActive = false;
    },

    // === RECIPES ===
    async loadRecipes() {
      this.recipes = await FitAPI.get("/api/recipes");
      for (const r of this.recipes) {
        if (!this.recipeScaleMap[r.id]) this.recipeScaleMap[r.id] = 1;
      }
    },

    openNewRecipeModal() {
      this.editingRecipeId = null;
      this.recipeForm = { name: "", notes: "", base_servings: 1, ingredients: [] };
      this.recipeIngSearch = "";
      this.modals.recipeForm = true;
    },

    openEditRecipeModal(rec) {
      this.editingRecipeId = rec.id;
      this.recipeForm = {
        name: rec.name,
        notes: rec.notes || "",
        base_servings: rec.base_servings || 1,
        ingredients: rec.ingredients.map((i) => ({
          product_id: i.product_id,
          name: i.name,
          grams: i.grams,
          kcal_per_100g: i.kcal_per_100g,
          protein_per_100g: i.protein_per_100g,
          fat_per_100g: i.fat_per_100g,
          carbs_per_100g: i.carbs_per_100g,
        })),
      };
      this.recipeIngSearch = "";
      this.modals.recipeForm = true;
    },

    addIngredientToRecipe(p) {
      const existing = this.recipeForm.ingredients.find((i) => i.product_id === p.id);
      if (existing) {
        existing.grams = Number(existing.grams) + (p.unit_grams || 50);
      } else {
        this.recipeForm.ingredients.push({
          product_id: p.id,
          name: p.name,
          grams: p.unit_grams || 100,
          kcal_per_100g: p.kcal_per_100g,
          protein_per_100g: p.protein_per_100g,
          fat_per_100g: p.fat_per_100g,
          carbs_per_100g: p.carbs_per_100g,
        });
      }
      this.recipeIngSearch = "";
    },

    removeIngredientFromRecipe(idx) {
      this.recipeForm.ingredients.splice(idx, 1);
    },

    recipeDraftMacrosPerServing() {
      const serv = Math.max(0.1, Number(this.recipeForm.base_servings || 1));
      let k = 0, p = 0, f = 0, c = 0;
      for (const i of this.recipeForm.ingredients) {
        const mult = Number(i.grams || 0) / 100;
        k += i.kcal_per_100g * mult;
        p += i.protein_per_100g * mult;
        f += i.fat_per_100g * mult;
        c += i.carbs_per_100g * mult;
      }
      return {
        kcal: Math.round(k / serv),
        protein: Math.round((p / serv) * 10) / 10,
        fat: Math.round((f / serv) * 10) / 10,
        carbs: Math.round((c / serv) * 10) / 10,
      };
    },

    async saveRecipe() {
      if (!this.recipeForm.name.trim()) return this.notify("Podaj nazwę przepisu", true);
      if (!this.recipeForm.ingredients.length) return this.notify("Dodaj przynajmniej 1 składnik", true);
      try {
        const body = {
          name: this.recipeForm.name.trim(),
          notes: this.recipeForm.notes || "",
          base_servings: Number(this.recipeForm.base_servings || 1),
          ingredients: this.recipeForm.ingredients.map((i) => ({
            product_id: i.product_id,
            grams: Number(i.grams),
          })),
        };
        if (this.editingRecipeId) {
          await FitAPI.put(`/api/recipes/${this.editingRecipeId}`, body);
          this.notify("Zaktualizowano przepis");
        } else {
          await FitAPI.post("/api/recipes", body);
          this.notify("Zapisano przepis");
        }
        this.modals.recipeForm = false;
        await this.loadRecipes();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteRecipe(rec) {
      if (!confirm(`Usunąć przepis „${rec.name}”?`)) return;
      try {
        await FitAPI.del(`/api/recipes/${rec.id}`);
        this.notify("Usunięto przepis");
        await this.loadRecipes();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    // === SHOPPING & PANTRY ===
    async loadShopping() {
      this.shoppingItems = await FitAPI.get("/api/shopping");
    },

    async loadPantry() {
      this.pantryItems = await FitAPI.get("/api/pantry");
    },

    shoppingByCategory(checked) {
      const items = this.shoppingItems.filter((i) => Boolean(i.is_checked) === checked);
      const groups = {};
      for (const it of items) {
        if (!groups[it.category]) groups[it.category] = [];
        groups[it.category].push(it);
      }
      return Object.entries(groups);
    },

    checkedShoppingCount() {
      return this.shoppingItems.filter((i) => Boolean(i.is_checked)).length;
    },

    setShopPreset(daysAhead) {
      this.shopGenFrom = localDateIso(0);
      this.shopGenTo = localDateIso(daysAhead);
    },

    async generateShopping() {
      try {
        const res = await FitAPI.post("/api/shopping/generate", {
          date_from: this.shopGenFrom,
          date_to: this.shopGenTo,
          subtract_pantry: this.shopGenSubtractPantry,
          replace_existing: false,
        });
        this.shoppingItems = res.items;
        this.notify(`Wygenerowano listę (${res.count} poz.)`);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async addManualShopping() {
      if (!this.shopManual.name.trim()) return;
      try {
        await FitAPI.post("/api/shopping", {
          name: this.shopManual.name.trim(),
          quantity_label: this.shopManual.quantity_label.trim() || "1 szt.",
          category: this.shopManual.category,
        });
        this.shopManual.name = "";
        await this.loadShopping();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async toggleShoppingCheck(item) {
      try {
        await FitAPI.patch(`/api/shopping/${item.id}`, { is_checked: !item.is_checked });
        await this.loadShopping();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteShoppingItem(item) {
      try {
        await FitAPI.del(`/api/shopping/${item.id}`);
        await this.loadShopping();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async moveCheckedToPantry() {
      try {
        const res = await FitAPI.post("/api/shopping/move-checked-to-pantry", {});
        this.notify(`Przeniesiono do lodówki: ${res.moved_to_pantry}, wyczyszczono: ${res.cleared_items}`);
        await Promise.all([this.loadShopping(), this.loadPantry()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    pantryByCategory() {
      const groups = {};
      for (const it of this.pantryItems) {
        if (!groups[it.category]) groups[it.category] = [];
        groups[it.category].push(it);
      }
      return Object.entries(groups);
    },

    openPantryAddModal(presetProduct = null) {
      this.pantrySearch = "";
      this.pantryForm = {
        product_id: presetProduct ? presetProduct.id : null,
        product_name: presetProduct ? presetProduct.name : "",
        quantity_grams: presetProduct?.unit_grams ? presetProduct.unit_grams * 2 : 300,
        always_in_stock: presetProduct?.macro_role === "seasoning",
        use_soon: false,
      };
      this.modals.pantryAdd = true;
    },

    selectProductForPantry(p) {
      this.pantryForm.product_id = p.id;
      this.pantryForm.product_name = p.name;
      this.pantryForm.quantity_grams = p.unit_grams ? p.unit_grams * 2 : 300;
      this.pantryForm.always_in_stock = p.macro_role === "seasoning";
    },

    async savePantryAdd() {
      if (!this.pantryForm.product_id) return this.notify("Wybierz produkt", true);
      try {
        await FitAPI.post("/api/pantry", {
          product_id: this.pantryForm.product_id,
          quantity_grams: Number(this.pantryForm.quantity_grams || 0),
          always_in_stock: Boolean(this.pantryForm.always_in_stock),
          use_soon: Boolean(this.pantryForm.use_soon),
        });
        this.modals.pantryAdd = false;
        this.notify("Zaktualizowano lodówkę");
        await this.loadPantry();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async adjustPantry(item, delta) {
      try {
        await FitAPI.patch(`/api/pantry/${item.id}`, { delta_grams: delta });
        await this.loadPantry();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    openPantryEditModal(item) {
      this.editingPantryItem = {
        ...item,
        always_in_stock: Boolean(item.always_in_stock),
        use_soon: Boolean(item.use_soon),
      };
      this.modals.pantryEdit = true;
    },

    async savePantryEdit() {
      if (!this.editingPantryItem?.id) return;
      try {
        await FitAPI.patch(`/api/pantry/${this.editingPantryItem.id}`, {
          quantity_grams: Number(this.editingPantryItem.quantity_grams || 0),
          always_in_stock: Boolean(this.editingPantryItem.always_in_stock),
          use_soon: Boolean(this.editingPantryItem.use_soon),
        });
        this.modals.pantryEdit = false;
        this.notify("Zapisano zmiany");
        await this.loadPantry();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deletePantryItem(item) {
      try {
        await FitAPI.del(`/api/pantry/${item.id}`);
        this.notify("Usunięto z lodówki");
        await this.loadPantry();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    // === SUGGESTIONS ("Co zjeść z lodówki?") ===
    async openSuggestionsModal() {
      this.suggMode = "remaining_today";
      this.suggTab = "recipes";
      this.aiRecipes = [];
      this.modals.suggestions = true;
      await this.fetchSuggestions();
    },

    async fetchSuggestions() {
      this.suggLoading = true;
      try {
        const body =
          this.suggMode === "remaining_today"
            ? { mode: "remaining_today", log_date: this.selectedDate }
            : {
                mode: "single_meal",
                target_kcal: Number(this.suggTargetKcal),
                min_protein: Number(this.suggMinProtein),
              };
        this.suggData = await FitAPI.post("/api/suggestions/local", body);
        if (!this.suggData.recipes.length && this.suggData.plates.length) {
          this.suggTab = "plates";
        }
      } catch (e) {
        this.notify(e.message, true);
      } finally {
        this.suggLoading = false;
      }
    },

    async eatSuggestedRecipe(rec, includeAddon = false) {
      try {
        const slot = this.guessMealSlot();
        await FitAPI.post("/api/meals", {
          log_date: this.selectedDate,
          meal_slot: slot,
          entry_type: "recipe",
          recipe_id: rec.recipe_id,
          cook_servings: rec.optimal_multiplier,
          eat_servings: rec.optimal_multiplier,
          deduct_from_pantry: true,
        });
        if (includeAddon && rec.addon) {
          await FitAPI.post("/api/meals", {
            log_date: this.selectedDate,
            meal_slot: slot,
            entry_type: "product",
            product_id: rec.addon.product_id,
            grams: rec.addon.grams,
            cook_servings: 1,
            eat_servings: 1,
            deduct_from_pantry: true,
          });
        }
        this.modals.suggestions = false;
        this.notify("Zalogowano posiłek i odjęto z lodówki!");
        await Promise.all([this.loadDay(), this.loadPantry()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async eatSuggestedPlate(plate) {
      try {
        await FitAPI.post("/api/meals", {
          log_date: this.selectedDate,
          meal_slot: this.guessMealSlot(),
          entry_type: "custom_plate",
          custom_name: plate.title,
          cook_servings: 1,
          eat_servings: 1,
          deduct_from_pantry: true,
          items: plate.items.map((it) => ({
            product_id: it.product_id,
            name: it.name,
            grams: it.grams,
          })),
        });
        this.modals.suggestions = false;
        this.notify("Zalogowano kompozycję i odjęto z lodówki!");
        await Promise.all([this.loadDay(), this.loadPantry()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async fetchAiChef() {
      this.aiLoading = true;
      this.suggTab = "ai";
      try {
        const body =
          this.suggMode === "remaining_today"
            ? { mode: "remaining_today", log_date: this.selectedDate }
            : {
                mode: "single_meal",
                target_kcal: Number(this.suggTargetKcal),
                min_protein: Number(this.suggMinProtein),
              };
        const res = await FitAPI.post("/api/suggestions/ai", body);
        this.aiRecipes = res.recipes || [];
      } catch (e) {
        this.notify(e.message, true);
      } finally {
        this.aiLoading = false;
      }
    },

    async eatAiRecipe(rec) {
      try {
        await FitAPI.post("/api/meals", {
          log_date: this.selectedDate,
          meal_slot: this.guessMealSlot(),
          entry_type: "custom_plate",
          custom_name: rec.name,
          cook_servings: 1,
          eat_servings: 1,
          deduct_from_pantry: true,
          items: rec.ingredients.map((i) => ({
            product_id: i.product_id,
            name: i.name,
            grams: i.grams,
          })),
        });
        this.modals.suggestions = false;
        this.notify("Zalogowano przepis AI!");
        await Promise.all([this.loadDay(), this.loadPantry()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async saveAiRecipeToDb(rec) {
      try {
        await FitAPI.post("/api/recipes", {
          name: rec.name,
          notes: rec.instructions || "",
          base_servings: 1,
          ingredients: rec.ingredients.map((i) => ({
            product_id: i.product_id,
            grams: i.grams,
          })),
        });
        this.notify("Zapisano przepis AI w bazie dań!");
        await this.loadRecipes();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    // === WORKOUTS ===
    async loadWorkouts() {
      const res = await FitAPI.get(`/api/workouts?ref_date=${localDateIso(0)}`);
      this.workouts = res.workouts || [];
      this.weekSummary = res.week_summary || { completed: 0, goal: 5 };
    },

    async loadExerciseNames() {
      this.exerciseNames = await FitAPI.get("/api/workouts/exercises");
      if (!this.selectedProgressExercise && this.exerciseNames.length) {
        this.selectedProgressExercise = this.exerciseNames[0];
        await this.loadExerciseProgress();
      }
    },

    async loadExerciseProgress() {
      if (!this.selectedProgressExercise) {
        this.exerciseProgressPoints = [];
        return;
      }
      const res = await FitAPI.get(
        `/api/workouts/exercises/progress?name=${encodeURIComponent(this.selectedProgressExercise)}`
      );
      this.exerciseProgressPoints = res.points || [];
      await this.$nextTick();
      FitCharts.renderExerciseChart("exerciseChart", this.exerciseProgressPoints, this.progressMetric);
    },

    openWorkoutModal(type = "gym") {
      this.workoutForm = {
        workout_date: localDateIso(0),
        activity_type: type,
        custom_type_name: "",
        duration_min: type === "swim" ? 45 : 60,
        distance_m: type === "swim" ? 1500 : null,
        difficulty: "",
        notes: "",
        exercises: [{ exercise_name: "", sets: [{ reps: 8, weight_kg: 60 }, { reps: 8, weight_kg: 60 }, { reps: 8, weight_kg: 60 }], lastHint: null }],
      };
      this.modals.workoutForm = true;
    },

    addExerciseBlock() {
      this.workoutForm.exercises.push({
        exercise_name: "",
        sets: [{ reps: 10, weight_kg: 40 }, { reps: 10, weight_kg: 40 }, { reps: 10, weight_kg: 40 }],
        lastHint: null,
      });
    },

    addSetToExercise(exBlock) {
      const prev = exBlock.sets[exBlock.sets.length - 1] || { reps: 8, weight_kg: 40 };
      exBlock.sets.push({ reps: prev.reps, weight_kg: prev.weight_kg });
    },

    async fetchLastExerciseHint(exBlock) {
      const name = (exBlock.exercise_name || "").trim();
      if (name.length < 2) {
        exBlock.lastHint = null;
        return;
      }
      try {
        const res = await FitAPI.get(`/api/workouts/exercises/last?name=${encodeURIComponent(name)}`);
        exBlock.lastHint = res.found ? res : null;
      } catch {
        exBlock.lastHint = null;
      }
    },

    applyLastHint(exBlock) {
      if (!exBlock.lastHint || !exBlock.lastHint.sets.length) return;
      exBlock.sets = exBlock.lastHint.sets.map((s) => ({ reps: s.reps, weight_kg: s.weight_kg }));
    },

    async saveWorkout() {
      try {
        const flatExercises = [];
        if (this.workoutForm.activity_type === "gym") {
          for (const blk of this.workoutForm.exercises) {
            const name = (blk.exercise_name || "").trim();
            if (!name) continue;
            blk.sets.forEach((s, idx) => {
              flatExercises.push({
                exercise_name: name,
                set_number: idx + 1,
                reps: Number(s.reps || 1),
                weight_kg: Number(s.weight_kg || 0),
              });
            });
          }
        }
        await FitAPI.post("/api/workouts", {
          workout_date: this.workoutForm.workout_date,
          activity_type: this.workoutForm.activity_type,
          custom_type_name: this.workoutForm.custom_type_name || "",
          duration_min: this.workoutForm.duration_min ? Number(this.workoutForm.duration_min) : null,
          distance_m: this.workoutForm.activity_type === "swim" && this.workoutForm.distance_m
            ? Number(this.workoutForm.distance_m)
            : null,
          difficulty: this.workoutForm.difficulty || "",
          notes: this.workoutForm.notes || "",
          exercises: flatExercises,
        });
        this.modals.workoutForm = false;
        this.notify("Zapisano trening!");
        await Promise.all([this.loadWorkouts(), this.loadExerciseNames()]);
        if (this.selectedProgressExercise) await this.loadExerciseProgress();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteWorkout(id) {
      if (!confirm("Usunąć ten trening?")) return;
      try {
        await FitAPI.del(`/api/workouts/${id}`);
        this.notify("Usunięto trening");
        await Promise.all([this.loadWorkouts(), this.loadExerciseNames()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    workoutLabel(w) {
      if (w.activity_type === "gym") return "Siłownia";
      if (w.activity_type === "swim") return "Basen";
      if (w.activity_type === "climb") return "Ścianka / Bouldering";
      return w.custom_type_name || "Trening";
    },

    // === WEIGHT ===
    async loadWeight() {
      this.weightStats = await FitAPI.get(`/api/weight?range_days=${this.weightRange}`);
      if (this.fitSubtab === "weight" && this.tab === "fitness") {
        await this.$nextTick();
        FitCharts.renderWeightChart("weightChart", this.weightStats.points);
      }
    },

    async switchFitSubtab(sub) {
      this.fitSubtab = sub;
      await this.$nextTick();
      if (sub === "weight") {
        FitCharts.renderWeightChart("weightChart", this.weightStats.points);
      } else if (this.selectedProgressExercise) {
        FitCharts.renderExerciseChart("exerciseChart", this.exerciseProgressPoints, this.progressMetric);
      }
    },

    async saveWeight() {
      const w = Number(String(this.weightForm.weight_kg).replace(",", "."));
      if (!w || w < 20 || w > 350) return this.notify("Podaj poprawną wagę (np. 78.4)", true);
      try {
        await FitAPI.post("/api/weight", {
          log_date: this.weightForm.log_date,
          weight_kg: Math.round(w * 10) / 10,
          notes: this.weightForm.notes || "",
        });
        this.weightForm.weight_kg = "";
        this.weightForm.notes = "";
        this.notify("Zapisano pomiar wagi");
        await this.loadWeight();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteWeight(logDate) {
      try {
        await FitAPI.del(`/api/weight/${logDate}`);
        this.notify("Usunięto pomiar");
        await this.loadWeight();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    // === SETTINGS, SUPPLEMENTS, BACKUP ===
    async loadSettings() {
      const s = await FitAPI.get("/api/settings");
      this.settingsForm = { ...s, ai_api_key: "" };
      this.pinEnabled = Boolean(s.pin_enabled);
      this.syncPctFromGrams();
      this.allSupplements = await FitAPI.get("/api/meals/supplements");
    },

    async openSettingsModal() {
      await this.loadSettings();
      this.pinSetupValue = "";
      this.modals.settings = true;
    },

    syncPctFromGrams() {
      const kcal = Math.max(800, Number(this.settingsForm.target_kcal || 2600));
      const pPct = Math.round(((Number(this.settingsForm.target_protein) * 4) / kcal) * 100);
      const fPct = Math.round(((Number(this.settingsForm.target_fat) * 9) / kcal) * 100);
      const cPct = Math.max(0, 100 - pPct - fPct);
      this.macroPct = { protein: pPct, fat: fPct, carbs: cPct };
    },

    syncGramsFromPct() {
      const kcal = Math.max(800, Number(this.settingsForm.target_kcal || 2600));
      this.settingsForm.target_protein = Math.round((kcal * (Number(this.macroPct.protein) / 100)) / 4);
      this.settingsForm.target_fat = Math.round((kcal * (Number(this.macroPct.fat) / 100)) / 9);
      this.settingsForm.target_carbs = Math.round((kcal * (Number(this.macroPct.carbs) / 100)) / 4);
    },

    async saveSettings() {
      if (this.macroInputMode === "percent") this.syncGramsFromPct();
      try {
        const body = {
          target_kcal: Number(this.settingsForm.target_kcal),
          target_protein: Number(this.settingsForm.target_protein),
          target_fat: Number(this.settingsForm.target_fat),
          target_carbs: Number(this.settingsForm.target_carbs),
          weekly_workout_goal: Number(this.settingsForm.weekly_workout_goal),
          ai_model: this.settingsForm.ai_model || "gemini-2.5-flash",
        };
        if (this.settingsForm.ai_api_key.trim()) {
          body.ai_api_key = this.settingsForm.ai_api_key.trim();
        }
        await FitAPI.put("/api/settings", body);
        this.notify("Zapisano ustawienia");
        await Promise.all([this.loadSettings(), this.loadDay(), this.loadWorkouts()]);
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async clearAiKey() {
      try {
        await FitAPI.put("/api/settings", { ai_api_key: "" });
        this.notify("Usunięto klucz AI");
        await this.loadSettings();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async addSupplement() {
      if (!this.newSupp.name.trim()) return;
      try {
        await FitAPI.post("/api/meals/supplements", {
          name: this.newSupp.name.trim(),
          dose: this.newSupp.dose.trim(),
        });
        this.newSupp = { name: "", dose: "" };
        this.allSupplements = await FitAPI.get("/api/meals/supplements");
        await this.loadDay();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async deleteSupplement(id) {
      try {
        await FitAPI.del(`/api/meals/supplements/${id}`);
        this.allSupplements = await FitAPI.get("/api/meals/supplements");
        await this.loadDay();
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async enablePinSetup() {
      if (!/^\d{4}$/.test(this.pinSetupValue)) {
        return this.notify("PIN musi mieć dokładnie 4 cyfry", true);
      }
      try {
        const res = await FitAPI.post("/api/settings/pin", { enabled: true, pin: this.pinSetupValue });
        FitAPI.setToken(res.token);
        this.pinEnabled = true;
        this.settingsForm.pin_enabled = true;
        this.pinSetupValue = "";
        this.notify("Włączono blokadę PIN");
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async disablePinSetup() {
      try {
        await FitAPI.post("/api/settings/pin", { enabled: false });
        FitAPI.clearToken();
        this.pinEnabled = false;
        this.settingsForm.pin_enabled = false;
        this.notify("Wyłączono blokadę PIN");
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async exportJsonBackup() {
      try {
        const data = await FitAPI.get("/api/settings/export");
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `fitpantry-backup-${localDateIso(0)}.json`;
        a.click();
        URL.revokeObjectURL(url);
        this.notify("Pobrano backup JSON");
      } catch (e) {
        this.notify(e.message, true);
      }
    },

    async importJsonBackup(event) {
      const file = event.target.files?.[0];
      if (!file) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        await FitAPI.post("/api/settings/import", parsed);
        this.notify("Zaimportowano backup JSON!");
        await this.loadInitialData();
      } catch (e) {
        this.notify(`Błąd importu: ${e.message}`, true);
      } finally {
        event.target.value = "";
      }
    },

    async downloadSqliteBackup() {
      try {
        const headers = {};
        const token = FitAPI.getToken();
        if (token) headers["X-Pin-Token"] = token;
        const res = await fetch("/api/settings/export-db", { headers });
        if (!res.ok) throw new Error("Nie udało się pobrać bazy SQLite");
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `fitpantry-app-${localDateIso(0)}.db`;
        a.click();
        URL.revokeObjectURL(url);
        this.notify("Pobrano kopię app.db");
      } catch (e) {
        this.notify(e.message, true);
      }
    },
  };
}
