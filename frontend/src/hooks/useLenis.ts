import { useEffect, useState } from 'react'
import type { RefObject } from 'react'
const media = '(prefers-reduced-motion: no-preference) and (hover: hover) and (pointer: fine)'
const key = 'veyra.decorative-motion'
export function useMotionChoice() {
  const [available, setAvailable] = useState(() => matchMedia(media).matches)
  const [paused, setPaused] = useState(() => {
    try {
      return localStorage.getItem(key) === 'off'
    } catch {
      return false
    }
  })
  useEffect(() => {
    const q = matchMedia(media),
      change = () => setAvailable(q.matches)
    change()
    q.addEventListener('change', change)
    return () => q.removeEventListener('change', change)
  }, [])
  return {
    available,
    enabled: available && !paused,
    toggle: () => {
      const next = !paused
      setPaused(next)
      try {
        localStorage.setItem(key, next ? 'off' : 'on')
      } catch {
        /* Optional preference, never clinical data. */
      }
    },
  }
}
export function useLenis(scope: RefObject<HTMLElement | null>, pathname: string, enabled: boolean) {
  useEffect(() => {
    if (!enabled || !['/', '/academy'].includes(pathname)) return
    const root = scope.current
    if (!root) return
    let disposed = false,
      stop: (() => void) | undefined
    // Never delay content or an upload on animation code. On chunk-load failure keep native scrolling.
    void import('./instrumentMotion')
      .then(({ startMotion }) => {
        if (!disposed) stop = startMotion(root)
      })
      .catch(() => {})
    return () => {
      disposed = true
      stop?.()
    }
  }, [scope, pathname, enabled])
}
