/**
 * Secure Authentication API service for Multi-Agent Orchestra.
 * Connects to FastAPI backend authentication endpoints.
 * All session requests include `credentials: "include"` to pass HTTP-only cookies.
 */

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "";

export interface UserProfile {
  id: string;
  email: string;
  is_email_verified: boolean;
  created_at: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  confirm_password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface VerifyEmailPayload {
  token: string;
}

export interface ResendVerificationPayload {
  email: string;
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface ResetPasswordPayload {
  token: string;
  new_password: string;
  confirm_password: string;
}

export interface ApiResponse<T = any> {
  success: boolean;
  data?: T;
  statusCode: number;
  error?: string;
  message?: string;
}

async function request<T = any>(
  endpoint: string,
  options: RequestInit = {}
): Promise<ApiResponse<T>> {
  const url = `${BACKEND_URL}${endpoint}`;
  try {
    const res = await fetch(url, {
      ...options,
      credentials: "include", // Essential for HTTP-only cookies
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });

    let json: any = null;
    try {
      json = await res.json();
    } catch {
      json = null;
    }

    if (!res.ok) {
      let errorMsg = "An unexpected error occurred.";
      if (json && json.detail) {
        if (typeof json.detail === "string") {
          errorMsg = json.detail;
        } else if (Array.isArray(json.detail)) {
          errorMsg = json.detail.map((d: any) => d.msg || d.message).join(", ");
        }
      } else if (json && json.message) {
        errorMsg = json.message;
      } else {
        errorMsg = `Server error (HTTP ${res.status})`;
      }

      return {
        success: false,
        statusCode: res.status,
        error: errorMsg,
      };
    }

    return {
      success: true,
      statusCode: res.status,
      data: json,
      message: json?.message,
    };
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    return {
      success: false,
      statusCode: 0,
      error: `Network error: could not connect to server (${msg})`,
    };
  }
}

export async function apiRegister(payload: RegisterPayload): Promise<ApiResponse<{ user: UserProfile; message: string }>> {
  return request("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function apiLogin(payload: LoginPayload): Promise<ApiResponse<{ user: UserProfile; message: string }>> {
  return request("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function apiLogout(): Promise<ApiResponse<{ message: string }>> {
  return request("/api/v1/auth/logout", {
    method: "POST",
  });
}

export async function apiGetCurrentUser(): Promise<ApiResponse<UserProfile>> {
  return request("/api/v1/auth/me", {
    method: "GET",
  });
}

export async function apiVerifyEmail(payload: VerifyEmailPayload): Promise<ApiResponse<{ message: string }>> {
  return request("/api/v1/auth/verify-email", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function apiResendVerification(payload: ResendVerificationPayload): Promise<ApiResponse<{ message: string }>> {
  return request("/api/v1/auth/resend-verification", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function apiForgotPassword(payload: ForgotPasswordPayload): Promise<ApiResponse<{ message: string }>> {
  return request("/api/v1/auth/forgot-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function apiResetPassword(payload: ResetPasswordPayload): Promise<ApiResponse<{ message: string }>> {
  return request("/api/v1/auth/reset-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
