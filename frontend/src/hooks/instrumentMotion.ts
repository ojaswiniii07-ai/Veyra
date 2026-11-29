import Lenis from 'lenis'
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
gsap.registerPlugin(ScrollTrigger)
export function startMotion(root: HTMLElement) {
  const lenis = new Lenis({
    lerp: 0.15,
    smoothWheel: true,
    syncTouch: false,
    autoRaf: false,
    anchors: false,
    stopInertiaOnNavigate: true,
    prevent: (el) => el.matches('input,textarea,select,dialog,[data-native-scroll]'),
  })
  const tick = (seconds: number) => lenis.raf(seconds * 1000)
  const off = lenis.on('scroll', ScrollTrigger.update)
  gsap.ticker.add(tick)
  let sweep: gsap.core.Timeline | undefined
  function scan() {
    const beam = root.querySelector('.film-sweep')
    if (!beam) return
    sweep?.kill()
    sweep = gsap
      .timeline()
      .fromTo(beam, { top: '8%', opacity: 0 }, { opacity: 0.8, duration: 0.18 })
      .to(beam, { top: '86%', duration: 1.05, ease: 'sine.inOut' }, 0)
      .to(beam, { opacity: 0, duration: 0.23 }, 0.82)
  }
  const ctx = gsap.context(() => {
    const marks = root.querySelectorAll('[data-arrive]')
    if (marks.length)
      gsap.from(marks, {
        y: 12,
        stagger: 0.045,
        duration: 0.48,
        ease: 'power2.out',
        clearProps: 'transform',
      })
    root
      .querySelectorAll('[data-trace]')
      .forEach((el) =>
        gsap.fromTo(
          el,
          { scaleX: 0.15 },
          {
            scaleX: 1,
            transformOrigin: 'left',
            ease: 'none',
            scrollTrigger: { trigger: el, start: 'top 95%', end: 'top 45%', scrub: 0.35 },
          },
        ),
      )
    scan()
  }, root)
  root.dataset.motionReady = 'on'
  root.addEventListener('veyra:plate', scan)
  return () => {
    root.removeEventListener('veyra:plate', scan)
    sweep?.kill()
    ctx.revert()
    root.querySelector<HTMLElement>('.film-sweep')?.removeAttribute('style')
    off()
    gsap.ticker.remove(tick)
    lenis.destroy()
    delete root.dataset.motionReady
  }
}
