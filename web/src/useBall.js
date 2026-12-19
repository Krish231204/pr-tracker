import { useCallback, useEffect, useLayoutEffect, useRef } from 'react';

const FLIGHT = 'cubic-bezier(0.3, 0.1, 0.5, 1)';
const ROLL = 'cubic-bezier(0.22, 1, 0.36, 1)';

const at = ({ x, y }) => `translate(${x}px, ${y}px)`;
const prefersStill = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Let the ball rise and fall: it gets bigger and its shadow moves away. */
function bounce(ball, options) {
  const [shadow, body] = ball.children;
  body.animate([{ transform: 'scale(1)' }, { transform: 'scale(2)' }, { transform: 'scale(1)' }], options);
  shadow.animate([
    { transform: 'translate(3px, 4px)', opacity: 0.45 },
    { transform: 'translate(26px, 44px) scale(1.5)', opacity: 0.2 },
    { transform: 'translate(3px, 4px)', opacity: 0.45 },
  ], options);
}

/**
 * Move the ball across the court.
 * Every place it can go to is an element with the class "spot".
 * While loading, the ball goes back and forth over the net.
 */
export function useBall(loading, target) {
  const courtRef = useRef(null);
  const ballRef = useRef(null);
  const position = useRef(null);

  const locate = useCallback((spot) => {
    const court = courtRef.current.getBoundingClientRect();
    const line = courtRef.current.clientLeft; // the ball is positioned inside the court's outer line
    const box = spot.getBoundingClientRect();
    return { x: box.left + box.width / 2 - court.left - line, y: box.top + box.height / 2 - court.top - line };
  }, []);

  const place = useCallback((point) => {
    position.current = point;
    ballRef.current.style.transform = at(point);
  }, []);

  const rollTo = useCallback((spot) => {
    const point = locate(spot);
    if (position.current && !prefersStill()) {
      const from = getComputedStyle(ballRef.current).transform;
      ballRef.current.getAnimations().forEach((animation) => animation.cancel());
      ballRef.current.animate([{ transform: from }, { transform: at(point) }], { duration: 420, easing: ROLL });
    }
    place(point);
  }, [locate, place]);

  useLayoutEffect(() => {
    const ball = ballRef.current;
    const { width, height } = courtRef.current.getBoundingClientRect();
    const sideways = width > 720;
    const left = sideways ? { x: width * 0.2, y: height * 0.62 } : { x: width / 2, y: height * 0.2 };
    const right = sideways ? { x: width * 0.8, y: height * 0.38 } : { x: width / 2, y: height * 0.8 };
    if (loading) {
      place(left);
      if (prefersStill()) return undefined;
      const options = { duration: 760, iterations: Infinity };
      ball.animate([{ transform: at(left) }, { transform: at(right) }], { ...options, direction: 'alternate', easing: 'linear' });
      bounce(ball, options);
      return () => ball.getAnimations({ subtree: true }).forEach((animation) => animation.cancel());
    }
    const spot = target && courtRef.current.querySelector(target);
    ball.hidden = !spot;
    if (!spot) return undefined;
    const end = locate(spot);
    if (!prefersStill()) {
      const start = (sideways ? end.x > width / 2 : end.y > height / 2) ? left : right;
      const options = { duration: 820, easing: FLIGHT };
      ball.animate([{ transform: at(start) }, { transform: at(end) }], options);
      bounce(ball, options);
    }
    place(end);
    return undefined;
  }, [loading, target, locate, place]);

  useEffect(() => {
    if (loading || !target) return undefined;
    const observer = new ResizeObserver(() => {
      const spot = courtRef.current?.querySelector(target);
      if (spot) place(locate(spot));
    });
    observer.observe(courtRef.current);
    return () => observer.disconnect();
  }, [loading, target, locate, place]);

  return { courtRef, ballRef, rollTo };
}
