// 账号接口，浏览器自动携带由服务端设置的会话 Cookie
import { get, post } from "@/api/http"

export type AuthMode = "login" | "register" | "reset"
export type MailPurpose = Exclude<AuthMode, "login">

export interface SessionInfo {
  email: string
  id: string
  mailReady: boolean
}

export interface Challenge {
  id: string
  image: string
}

// 登录和发信各自消费一张图片验证码
interface Graphics {
  email: string
  captchaId: string
  captcha: string
}

export const sessionInfo = (): Promise<SessionInfo> => get("/auth/session")
export const newChallenge = (): Promise<Challenge> => get("/auth/captcha")
export const sendCode = (body: Graphics & { purpose: MailPurpose }): Promise<{ retryAfter: number }> =>
  post("/auth/code", body)

export const login = (body: Graphics & { password: string }): Promise<SessionInfo> => post("/auth/login", body)
export const logout = (): Promise<void> => post("/auth/logout", {})

// 校验邮箱后注册或重置密码，重置后重新登录
export const verifyEmail = (mode: MailPurpose, email: string, code: string, password: string): Promise<void> =>
  post("/auth/" + mode, { email, code, password })
