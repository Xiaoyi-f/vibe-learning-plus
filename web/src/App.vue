<script setup lang="ts">
// 根组件 只放一个路由出口 页面自己管自己的提示条
import { onMounted, onUnmounted, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import AuthDialog from "@/components/AuthDialog.vue"
import { account, authMode, checkSession, sessionFailed, syncTabs } from "@/stores/account"

const route = useRoute()
const router = useRouter()

// 通过收藏链接或地址栏直达学习页时也要登录
watch(() => [account.value, route.name], () => {
  if (account.value && !account.value.id && route.name === "topic") {
    authMode.value = "login"
    void router.replace("/")
  }
})

onMounted(() => {
  window.addEventListener("storage", syncTabs)
  void checkSession()
})
onUnmounted(() => window.removeEventListener("storage", syncTabs))
</script>

<template>
  <template v-if="account">
    <router-view v-if="account.id || route.name === 'home'" />
    <AuthDialog v-if="authMode" />
  </template>
  <div v-else class="session-status" role="status">
    <template v-if="sessionFailed">
      暂时无法连接账号服务
      <button class="btn" type="button" @click="checkSession">重试</button>
    </template>
    <span v-else class="status">正在打开 Vibe Learning…</span>
  </div>
</template>

<style scoped>
.session-status { height: 100%; display: flex; align-items: center; justify-content: center; gap: 12px; }
</style>
