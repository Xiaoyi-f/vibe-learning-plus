// 当前登录状态来自服务端，浏览器存储只用来通知别的标签页刷新
import { ref, shallowRef } from "vue"
import { sessionInfo, type AuthMode, type SessionInfo } from "@/api/account"

export const account = shallowRef<SessionInfo>()
export const authMode = ref<AuthMode | null>(null)
export const sessionFailed = ref(false)
const CHANGE = "vl:account-change:v1"

// 在渲染学习记录之前确认账号
export async function checkSession(): Promise<void> {
  sessionFailed.value = false
  try {
    account.value = await sessionInfo()
  } catch {
    sessionFailed.value = true
  }
}

// 切换账号时销毁上一账号的页面和内存状态
export function accountChanged(): void {
  try {
    localStorage.setItem(CHANGE, String(Date.now()))
  } catch {
    // 禁用本地存储时当前页面仍可切换
  }
  window.location.replace("/")
}

export function syncTabs(event: StorageEvent): void {
  if (event.key === CHANGE) {
    window.location.reload()
  }
}
