/**
 * Auth API module.
 */

import { apiRequest } from "./client";
import axios from "axios";

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

interface UserResponse {
  id: string;
  email: string;
  role: string;
  name: string;
  department: string;
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  // Use raw axios to avoid interceptor loop
  const res = await axios.post<TokenResponse>("/api/v1/auth/login", { email, password });
  return res.data;
}

export async function refreshToken(token: string): Promise<TokenResponse> {
  const res = await axios.post<TokenResponse>("/api/v1/auth/refresh", { refresh_token: token });
  return res.data;
}

export async function logout(token: string): Promise<void> {
  await apiRequest({ method: "POST", url: "/auth/logout", data: { refresh_token: token } });
}

export async function getMe(): Promise<UserResponse> {
  return apiRequest<UserResponse>({ url: "/auth/me" });
}
