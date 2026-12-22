import { createContext, useContext } from "react";

/** Places in the top bar that a page fills with its own title and actions, so no screen names itself twice. */
export interface PageSlots { title: HTMLElement | null; actions: HTMLElement | null }
export const PageSlotsContext = createContext<PageSlots>({ title: null, actions: null });
export const usePageSlots = () => useContext(PageSlotsContext);
