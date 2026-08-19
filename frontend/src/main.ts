import { createApp } from "vue";
import { createPinia } from "pinia";
import ElementPlus from "element-plus";
import "element-plus/dist/index.css";
import App from "./App.vue";
import router from "./router";
import "@/assets/styles/themes.css";
import "./style.css";
import "@/assets/styles/auth.css";
import { useThemeStore } from "@/stores/theme";

const app = createApp(App);
const pinia = createPinia();
app.use(pinia);
app.use(router);
app.use(ElementPlus);

const themeStore = useThemeStore();
themeStore.init();

app.mount("#app");
