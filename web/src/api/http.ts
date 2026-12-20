// axios 封装 统一解包 { code, message, data } code 为 0 才算成功

import axios, { type AxiosRequestConfig } from "axios"
import { ElMessage } from "element-plus"

// 后端统一返回结构
interface BaseResponse<T> {
  code: number
  message: string
  data: T
}

// 认证表单只接收错误码和提示，避免把含密码的请求对象传给页面
export class AuthRequestError extends Error {
  // 保留服务端业务码，表单按出错的字段显示提示
  readonly code: number

  constructor(code: number, message: string) {
    super(message)
    this.code = code
  }
}

const service = axios.create({
  baseURL: "/api",
  timeout: 15000,
  withCredentials: true
})

// 发请求前原样放行 留钩子以后加
service.interceptors.request.use((config) => config)

// 网络层出错统一提示 业务层的 code 在 unwrap 里判
service.interceptors.response.use(
  (response) => response,
  (error) => {
    const message = error?.response?.data?.message || error?.message || "网络请求失败"
    if (error?.response?.status === 401 && !error.config?.url?.startsWith("/auth/")) {
      window.location.replace("/")
    } else if (error.config?.url?.startsWith("/auth/") && error.config?.url !== "/auth/logout") {
      // 原生对话框会遮住页面提示，认证错误交给表单就近显示
      const data = error.response?.data
      return Promise.reject(new AuthRequestError(data?.code ?? -1, data?.message ?? "暂时无法连接账号服务"))
    } else {
      ElMessage.error(String(message))
    }
    return Promise.reject(error instanceof Error ? error : new Error(String(message)))
  }
)

// 解包 业务码不是 0 就抛错并提示
function unwrap<T>(payload: BaseResponse<T>): T {
  if (!payload || payload.code !== 0) {
    const message = payload?.message || "请求失败"
    ElMessage.error(message)
    throw new Error(message)
  }
  return payload.data
}

// GET 请求
export async function get<T>(url: string, params?: Record<string, unknown>): Promise<T> {
  const response = await service.get<BaseResponse<T>>(url, { params })
  return unwrap(response.data)
}

// PUT 请求
export async function put<T>(url: string, body: unknown, params?: Record<string, unknown>): Promise<T> {
  const config: AxiosRequestConfig = { params }
  const response = await service.put<BaseResponse<T>>(url, body, config)
  return unwrap(response.data)
}

// POST 请求
export async function post<T>(url: string, body: unknown, params?: Record<string, unknown>): Promise<T> {
  const response = await service.post<BaseResponse<T>>(url, body, { params })
  return unwrap(response.data)
}

// DELETE 请求
export async function del<T>(url: string, params?: Record<string, unknown>): Promise<T> {
  const response = await service.delete<BaseResponse<T>>(url, { params })
  return unwrap(response.data)
}

export default service
