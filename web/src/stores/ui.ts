// 界面层的少量持久偏好 用 pinia 持久化插件存本地

import { defineStore } from "pinia"
import { ref } from "vue"
import { account } from "@/stores/account"

// 记上一次写的问题 下次进首页能接着改
export const useUiStore = defineStore(
  "ui",
  () => {
    const lastQuestion = ref("")
    // 只在建好项目后的首次跳转中交接问题，刷新或后退不自动重发
    const first = ref<{ slug: string; question: string } | null>(null)
    return { lastQuestion, first }
  },
  {
    // 只存这一个字段
    persist: {
      pick: ["lastQuestion"],
      storage: {
        getItem: () => {
          const id = account.value?.id
          return id ? localStorage.getItem("vl:home:v1:" + id) : sessionStorage.getItem("vl:guest:v1")
        },
        setItem: (_key, value) => {
          const id = account.value?.id
          if (id) {
            localStorage.setItem("vl:home:v1:" + id, value)
          } else {
            sessionStorage.setItem("vl:guest:v1", value)
          }
        }
      }
    }
  }
)
