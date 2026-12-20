<script setup lang="ts">
// 登录、注册和找回密码共享邮箱，图片验证码和邮箱验证码由后端验证
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue"
import { login, newChallenge, sendCode, verifyEmail, type AuthMode, type Challenge } from "@/api/account"
import { AuthRequestError } from "@/api/http"
import LearnIcon from "@/components/LearnIcon.vue"
import { account, accountChanged, authMode } from "@/stores/account"
import { useUiStore } from "@/stores/ui"

const ui = useUiStore()
const titles = { login: "登录", register: "注册", reset: "找回密码" }
const mode = computed(() => authMode.value ?? "login")
const needsMail = computed(() => mode.value !== "login")
const dialog = ref<HTMLDialogElement>()
const mailbox = ref<HTMLInputElement>()
const graphics = ref<HTMLInputElement>()
const mailInput = ref<HTMLInputElement>()
const email = ref("")
const password = ref("")
const confirmPassword = ref("")
const captcha = ref("")
const code = ref("")
const image = ref<Challenge>()
const busy = ref(false)
const loadingImage = ref(false)
const reveal = ref(false)
const message = ref("")
const loginError = ref("")
const pictureError = ref("")
const imageError = ref("")
const notice = ref("")
const sentTo = ref("")
const seconds = ref(0)
const remaining = computed(() => sentTo.value === mode.value + email.value.toLowerCase() ? seconds.value : 0)
let timer = 0
let imageRequest = 0

// 只有服务端已通过图片校验，才会返回邮箱或密码错误
function showError(error: unknown): void {
  if (error instanceof AuthRequestError && error.code === 40102) {
    const spaces = password.value !== password.value.trim() ? "密码首尾有空格，请核对。" : ""
    loginError.value = error.message + "。" + spaces + "图片验证已通过，重试请填新图。"
  } else if (error instanceof AuthRequestError && error.code === 40010) {
    pictureError.value = "上一张验证码错误或已过期，请填写新图。"
  } else {
    message.value = error instanceof Error ? error.message : "操作失败，请重试"
  }
}

// 每张图片只能验证一次，换图时清空旧输入
async function refresh(): Promise<void> {
  const id = ++imageRequest
  imageError.value = ""
  image.value = undefined
  loadingImage.value = true
  captcha.value = ""
  try {
    const result = await newChallenge()
    if (id === imageRequest) {
      image.value = result
    }
  } catch (error) {
    if (id === imageRequest) {
      imageError.value = (error as Error).message
    }
  } finally {
    if (id === imageRequest) {
      loadingImage.value = false
    }
  }
}

// 手动换图时上一张图的提示同时失效
function changePicture(): void {
  pictureError.value = ""
  void refresh()
}

// 切换表单时清除密码和一次性验证码
async function change(next: AuthMode): Promise<void> {
  if (busy.value) {
    return
  }
  authMode.value = next
  reveal.value = false
  password.value = ""
  confirmPassword.value = ""
  code.value = ""
  loginError.value = ""
  pictureError.value = ""
  message.value = ""
  notice.value = ""
  void refresh()
  await nextTick()
  mailbox.value?.focus()
}

function proof(): { email: string; captcha: string; captchaId: string } {
  return { email: email.value.trim(), captcha: captcha.value, captchaId: image.value?.id ?? "" }
}

// 服务端确认发送后才开始计时
async function requestCode(): Promise<void> {
  const purpose = mode.value
  if (purpose === "login" || busy.value || remaining.value || !mailbox.value?.reportValidity()) {
    return
  }
  if (!image.value || !/^\d{4}$/.test(captcha.value)) {
    pictureError.value = "请先填写 4 位图片验证码"
    graphics.value?.focus()
    return
  }
  message.value = ""
  pictureError.value = ""
  notice.value = ""
  busy.value = true
  try {
    const result = await sendCode({ ...proof(), purpose })
    sentTo.value = purpose + email.value.toLowerCase()
    seconds.value = result.retryAfter
    const until = Date.now() + result.retryAfter * 1000
    window.clearInterval(timer)
    timer = window.setInterval(() => {
      seconds.value = Math.max(0, Math.ceil((until - Date.now()) / 1000))
      if (!seconds.value) {
        window.clearInterval(timer)
      }
    }, 1000)
    notice.value = "请查收邮件，验证码 10 分钟内有效"
    code.value = ""
    await nextTick()
    mailInput.value?.focus()
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
    void refresh()
  }
}

// 保留登录前输入的首问，不覆盖账号已有的草稿
function continueDraft(id: string): void {
  try {
    const key = "vl:home:v1:" + id
    if (ui.lastQuestion && !JSON.parse(localStorage.getItem(key) ?? "{}").lastQuestion) {
      localStorage.setItem(key, JSON.stringify({ lastQuestion: ui.lastQuestion }))
    }
    sessionStorage.removeItem("vl:guest:v1")
  } catch {
    // 浏览器限制存储时仍可登录
  }
}

// 注册和重置密码后回到登录表单
async function submit(): Promise<void> {
  if (busy.value) {
    return
  }
  message.value = ""
  loginError.value = ""
  pictureError.value = ""
  notice.value = ""
  if (needsMail.value && password.value !== confirmPassword.value) {
    message.value = "两次输入的密码不一致"
    return
  }
  busy.value = true
  try {
    if (mode.value === "login") {
      const user = await login({ ...proof(), password: password.value })
      continueDraft(user.id)
      accountChanged()
    } else {
      const registered = mode.value === "register"
      await verifyEmail(mode.value, email.value.trim(), code.value, password.value)
      busy.value = false
      await change("login")
      notice.value = registered ? "注册成功，请登录" : "密码已重置，请用新密码登录"
    }
  } catch (error) {
    showError(error)
    if (mode.value === "login") {
      void refresh()
    }
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  dialog.value?.showModal()
  mailbox.value?.focus()
  void refresh()
})

onUnmounted(() => {
  window.clearInterval(timer)
  imageRequest++
})
</script>

<template>
  <!-- 原生对话框管理焦点和退出键 -->
  <dialog ref="dialog" aria-labelledby="auth-title" @cancel.prevent="!busy && dialog?.close()"
    @close="authMode = null" @click.self="!busy && dialog?.close()">
    <form @submit.prevent="submit">
      <button class="close" type="button" aria-label="关闭" :disabled="busy" @click="dialog?.close()">
        <LearnIcon name="close" />
      </button>
      <img src="/vibe.svg" alt="" width="42" height="42" />
      <h2 id="auth-title">{{ titles[mode] }}{{ mode === "reset" ? "" : " Vibe Learning" }}</h2>
      <label for="auth-email">邮箱</label>
      <input id="auth-email" ref="mailbox" v-model.trim="email" type="email" autocomplete="username"
        @input="loginError = ''" :aria-describedby="loginError ? 'login-error' : undefined"
        required maxlength="254" placeholder="请输入邮箱地址" :readonly="busy" />
      <label for="auth-password">{{ mode === "reset" ? "新密码" : "密码" }}</label>
      <div class="password">
        <input id="auth-password" v-model="password" :type="reveal ? 'text' : 'password'"
          @input="loginError = ''" :aria-describedby="loginError ? 'login-error' : undefined"
          :autocomplete="needsMail ? 'new-password' : 'current-password'" required minlength="10" maxlength="128"
          :readonly="busy" :placeholder="needsMail ? '10 至 128 个字符' : '请输入密码'" />
        <button type="button" class="eye" :aria-label="reveal ? '隐藏密码' : '显示密码'" @click="reveal = !reveal">
          <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6">
            <path d="M2 12Q12-3 22 12 12 27 2 12Z" /><circle cx="12" cy="12" r="3" />
            <path v-if="reveal" d="M3 3l18 18" />
          </svg>
        </button>
      </div>
      <p v-if="loginError" id="login-error" class="warning" role="alert">{{ loginError }}</p>
      <template v-if="needsMail">
        <label for="auth-confirm">确认密码</label>
        <input id="auth-confirm" v-model="confirmPassword" type="password" required autocomplete="new-password"
          :readonly="busy" maxlength="128" placeholder="再次输入密码" />
      </template>
      <template v-if="!needsMail || !remaining">
        <label for="auth-captcha">图片验证码</label>
        <div class="field-row">
          <input id="auth-captcha" ref="graphics" v-model.trim="captcha" autocomplete="off" inputmode="numeric"
            @input="pictureError = ''" :aria-describedby="pictureError || imageError ? 'picture-error' : undefined"
            :required="!needsMail" :readonly="busy" pattern="[0-9]{4}" maxlength="4" placeholder="4 位数字" />
          <button type="button" class="picture" :disabled="busy || loadingImage" aria-label="换一张图片验证码"
            title="换一张" @click="changePicture">
            <img v-if="image" :src="image.image" alt="图片验证码" />
            <span v-else>{{ loadingImage ? "加载中…" : "重新加载" }}</span>
          </button>
        </div>
        <p v-if="pictureError || imageError" id="picture-error" class="warning" role="alert">{{ imageError || pictureError }}</p>
      </template>
      <template v-if="needsMail">
        <label for="auth-code">邮箱验证码</label>
        <div class="field-row">
          <input id="auth-code" ref="mailInput" v-model.trim="code" inputmode="numeric" pattern="[0-9]{6}" required
            :readonly="busy" maxlength="6" autocomplete="one-time-code" placeholder="6 位数字" />
          <button class="request-code" type="button"
            :disabled="busy || !!remaining || !image || !account?.mailReady" @click="requestCode">
            {{ remaining ? remaining + " 秒后重发" : "获取验证码" }}
          </button>
        </div>
        <p v-if="!account?.mailReady" class="warning">163 邮箱发信服务尚未配置，暂时无法获取验证码。</p>
      </template>
      <p v-if="message" class="warning" role="alert">{{ message }}</p>
      <p v-else-if="notice" class="success" role="status">{{ notice }}</p>
      <button class="submit" type="submit" :disabled="busy || (needsMail ? !account?.mailReady : !image)">
        {{ busy ? "处理中…" : mode === "reset" ? "重置密码" : titles[mode] }}
      </button>
      <div class="switches">
        <button v-if="mode === 'login'" type="button" @click="change('reset')">忘记密码？</button>
        <button v-if="mode === 'login'" type="button" @click="change('register')">注册账号</button>
        <button v-else type="button" @click="change('login')">返回登录</button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
/* 与首页卡片同色，手机键盘展开时表单内部可滚动 */
dialog {
  margin: auto;
  width: min(420px, 100vw - 28px);
  max-height: calc(100dvh - 32px);
  background: var(--sheet);
  color: var(--ink);
  border: 1px solid var(--rule);
  border-radius: 24px;
  box-shadow: 0 22px 70px #082f2526;
}
dialog::backdrop { background: #0b322945; backdrop-filter: blur(5px); }
form { padding: 28px 32px; font-size: 14px; }
form > img { margin: auto; }
h2 { text-align: center; font-size: 22px; font-weight: 700; margin: 9px 0 20px; }
label { display: block; color: var(--ink-2); font-size: 13px; font-weight: 600; margin: 13px 0 6px; }
input {
  min-width: 0;
  width: 100%;
  height: 44px;
  padding: 0 13px;
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 12px;
}
input:focus { outline: 0; border-color: var(--mint); box-shadow: 0 0 0 3px var(--accent-soft); }
.field-row, .switches { display: flex; gap: 10px; justify-content: space-between; }
button { display: grid; place-items: center; color: var(--accent); font-weight: 600; cursor: pointer; }
button:disabled { opacity: .58; cursor: default; }
.eye, .close { position: absolute; width: 40px; height: 40px; color: var(--ink-3); border-radius: 12px; }
.eye { right: 3px; top: 2px; }
.close { top: 12px; right: 12px; }
.eye:hover, .close:hover { background: var(--accent-soft); color: var(--accent); }
.password { position: relative; }
.password input { padding-right: 44px; }
.field-row button { flex: none; width: 120px; height: 44px; border-radius: 12px; background: var(--accent-soft); overflow: hidden; }
.picture img { width: 100%; height: 100%; }
.warning, .success { margin-top: 12px; font-size: 13px; overflow-wrap: anywhere; }
.warning { color: var(--r-contrast); }
.success { color: var(--accent); }
.submit { width: 100%; margin-top: 22px; background: var(--accent); color: var(--accent-ink); height: 46px; border-radius: 12px; font-size: 15px; }
.submit:enabled:hover { background: color-mix(in srgb, var(--accent), var(--ink) 15%); }
.switches { margin-top: 14px; font-size: 13px; }
.switches button:only-child { margin: auto; }
@media (max-width: 520px) {
  form { padding: 22px 20px; }
  input { font-size: 16px; }
  .field-row button { width: 105px; font-size: 13px; }
}
</style>
