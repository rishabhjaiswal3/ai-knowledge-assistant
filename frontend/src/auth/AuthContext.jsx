import { createContext, useCallback, useContext } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { getMe, logout as logoutRequest } from '../api/auth'

const AuthContext = createContext(null)
const ME_KEY = ['me']

export function AuthProvider({ children }) {
  const queryClient = useQueryClient()

  // JavaScript can't read the HTTP-only cookie, so we ask the server who we are.
  // 200 → logged in; 401 → logged out.
  const { data: me, isPending } = useQuery({
    queryKey: ME_KEY,
    queryFn: async () => {
      try {
        return await getMe()
      } catch (error) {
        if (error.status === 401) return null
        throw error
      }
    },
    staleTime: 5 * 60 * 1000,
  })

  // Call after a successful login/register: the cookie is set, so reload "me".
  const refresh = useCallback(() => queryClient.invalidateQueries({ queryKey: ME_KEY }), [queryClient])

  const logout = useCallback(async () => {
    try {
      await logoutRequest()
    } finally {
      // Mark "logged out" on the SAME query the app is watching (removing it first would leave
      // components subscribed to the old, still-logged-in entry), then drop every other org's data.
      queryClient.setQueryData(ME_KEY, null)
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== ME_KEY[0] })
    }
  }, [queryClient])

  return (
    <AuthContext.Provider value={{ me, isLoggedIn: Boolean(me), isLoading: isPending, refresh, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
