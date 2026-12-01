import { request } from './client'
import type { Paginated } from '../../types/api'

export interface AdminStudentAccount {
  id: string
  email: string
  display_name: string | null
  status: string
  roles: string[]
  created_at: string | null
  last_login_at: string | null
  profile_exists: boolean
  profile_complete: boolean
  saved_count: number
  run_count: number
}

export interface AdminStudentShortlist {
  user_id: string
  email: string
  display_name: string | null
  saved_count: number
  run_count: number
  saved_programs: {
    program_id: string
    program_name: string
    university_name: string
    country_code: string
    saved_at: string | null
  }[]
  recent_runs: {
    id: string
    status: string
    created_at: string | null
    completed_at: string | null
    result_count: number
  }[]
}

export const adminStudents = {
  accounts(query: { page?: number; page_size?: number; search?: string } = {}) {
    return request<Paginated<AdminStudentAccount>>('/admin/student-accounts', { query })
  },
  shortlists(query: { page?: number; page_size?: number; search?: string; user_id?: string } = {}) {
    return request<Paginated<AdminStudentShortlist>>('/admin/student-shortlists', { query })
  },
}
