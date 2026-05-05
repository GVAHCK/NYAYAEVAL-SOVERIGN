/**
 * Axios client — NO AUTH (prototype demo).
 */

import axios, { AxiosRequestConfig, AxiosResponse } from "axios";

const api = axios.create({
  baseURL: "/api/v1",
  headers: { "Content-Type": "application/json" },
  timeout: 30000,
});

// No auth interceptor — open API for prototype
api.interceptors.response.use(
  (res) => res,
  (error) => {
    console.error("API Error:", error.response?.data ?? error.message);
    // Extract RFC 7807 detail
    if (error.response?.data?.detail) {
      return Promise.reject(new Error(error.response.data.detail));
    }
    return Promise.reject(error);
  }
);

/**
 * Typed API request wrapper.
 */
export async function apiRequest<T>(config: AxiosRequestConfig): Promise<T> {
  const response: AxiosResponse<T> = await api(config);
  return response.data;
}

export { api };
export default api;
