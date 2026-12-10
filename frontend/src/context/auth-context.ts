import { createContext, useContext } from 'react'
import type { RegisterInput, User } from '../api/types'

export type AuthContextValue = {
    user: User | null
    status: 'loading' | 'ready'
    login: (email: string, password: string) => Promise<void>
    register: (input: RegisterInput) => Promise<void>
    updateProfile: (changes: Partial<Pick<User, 'display_name' | 'timezone'>>) => Promise<void>
    logout: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
    const value = useContext(AuthContext)
    if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
    return value
}