import { AnimatePresence, motion } from 'framer-motion';

import type { HTMLMotionProps, Transition } from 'framer-motion';

/**
 * Chakra UI v2's `ScaleFade` and `SlideFade`, which Chakra UI v3 removed, rebuilt on
 * framer-motion with the same motion and timing.
 */

const enter: Transition = { duration: 0.2, ease: [0, 0, 0.2, 1] };
const exit: Transition = { duration: 0.1, ease: [0.4, 0, 1, 1] };

interface TransitionProps extends Omit<HTMLMotionProps<'div'>, 'initial' | 'animate' | 'exit'> {
  /** Show the content. */
  in: boolean;
  /** Remove the content once hidden, instead of keeping it, invisible, in the page. */
  unmountOnExit?: boolean;
}

interface ScaleFadeProps extends TransitionProps {
  /** The scale the content grows from. */
  initialScale?: number;
}

interface SlideFadeProps extends TransitionProps {
  /** The horizontal distance, in pixels, the content slides in from. */
  offsetX?: number;
  /** The vertical distance, in pixels, the content slides in from. */
  offsetY?: number;
}

export const ScaleFade = (props: ScaleFadeProps): JSX.Element => {
  const { in: isOpen, unmountOnExit = false, initialScale = 0.95, ...rest } = props;
  const variants = {
    exit: { opacity: 0, scale: initialScale, transition: exit },
    enter: { opacity: 1, scale: 1, transition: enter },
  };
  const show = unmountOnExit ? isOpen : true;
  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial="exit"
          animate={isOpen || unmountOnExit ? 'enter' : 'exit'}
          exit="exit"
          variants={variants}
          {...rest}
        />
      )}
    </AnimatePresence>
  );
};

export const SlideFade = (props: SlideFadeProps): JSX.Element => {
  const { in: isOpen, unmountOnExit = false, offsetX = 0, offsetY = 8, ...rest } = props;
  const variants = {
    exit: { opacity: 0, x: offsetX, y: offsetY, transition: exit },
    enter: { opacity: 1, x: 0, y: 0, transition: enter },
  };
  const show = unmountOnExit ? isOpen : true;
  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial="exit"
          animate={isOpen || unmountOnExit ? 'enter' : 'exit'}
          exit="exit"
          variants={variants}
          {...rest}
        />
      )}
    </AnimatePresence>
  );
};
