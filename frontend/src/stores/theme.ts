import { defineStore } from "pinia";
import { ref, watch } from "vue";

export type ThemeName = "ink" | "dawn" | "night";

export const useThemeStore = defineStore("theme", () => {
  const STORAGE_KEY = "wenqi-theme";
  const DEFAULT_THEME: ThemeName = "ink";

  const saved = localStorage.getItem(STORAGE_KEY) as ThemeName | null;
  const current = ref<ThemeName>(saved && ["ink", "dawn", "night"].includes(saved) ? saved : DEFAULT_THEME);

  function setTheme(name: ThemeName) {
    current.value = name;
    document.documentElement.setAttribute("data-theme", name);
    localStorage.setItem(STORAGE_KEY, name);
  }

  function cycle() {
    const order: ThemeName[] = ["ink", "dawn", "night"];
    const idx = order.indexOf(current.value);
    setTheme(order[(idx + 1) % order.length]);
  }

  function init() {
    document.documentElement.setAttribute("data-theme", current.value);
  }

  const themeLabel: Record<ThemeName, string> = {
    ink: "墨契",
    dawn: "晨光",
    night: "暗夜",
  };

  return { current, setTheme, cycle, init, themeLabel };
});
