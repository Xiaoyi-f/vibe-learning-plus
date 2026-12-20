<script setup lang="ts">
// 首页右上角的登录注册入口，登录后显示邮箱及退出操作
import { ref } from "vue"
import { logout } from "@/api/account"
import { account, accountChanged, authMode } from "@/stores/account"

const busy = ref(false)

// 等服务端注销完成再清理页面
async function signOut(): Promise<void> {
  busy.value = true
  try {
    await logout()
    accountChanged()
  } catch {
    busy.value = false
  }
}
</script>

<template>
  <div class="account-menu">
    <template v-if="account?.id">
      <span :title="account.email">{{ account.email }}</span>
      <button type="button" :disabled="busy" @click="signOut">退出登录</button>
    </template>
    <template v-else>
      <button type="button" @click="authMode = 'login'">登录</button>
      <button type="button" class="register" @click="authMode = 'register'">注册</button>
    </template>
  </div>
</template>

<style scoped>
/* 窄屏中长邮箱截断，始终保留退出入口 */
.account-menu { display: flex; align-items: center; gap: 12px; min-width: 0; font-size: 14px; margin-left: 10px; }
.account-menu span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--ink-2); font-size: 13px; }
button { white-space: nowrap; padding: 7px 12px; color: var(--ink-2); font-weight: 600; cursor: pointer; border-radius: 11px; }
button:hover { color: var(--accent); background: var(--accent-soft); }
.register { color: var(--accent-ink); background: var(--accent); padding-inline: 20px; }
.register:hover { color: var(--accent-ink); background: color-mix(in srgb, var(--accent), var(--ink) 16%); }
@media (max-width: 520px) {
  .account-menu { gap: 5px; }
  button { padding: 6px 9px; }
  .register { padding-inline: 14px; }
}
</style>
