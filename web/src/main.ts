// 应用入口 注册顺序固定 插件在 pinia 之后 use

import { createPinia } from "pinia"
import piniaPluginPersistedstate from "pinia-plugin-persistedstate"
import { createApp } from "vue"

import "element-plus/dist/index.css"
import "@/style.css"

import App from "@/App.vue"
import router from "@/router"

const app = createApp(App)
const pinia = createPinia()
pinia.use(piniaPluginPersistedstate)
app.use(pinia)
app.use(router)
app.mount("#app")
