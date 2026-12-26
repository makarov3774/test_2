import { createContext, useContext } from 'react';

export interface FieldContextValue {
  id?: string;
  describedBy?: string;
  invalid?: boolean;
  required?: boolean;
}

export const FieldContext = createContext<FieldContextValue>({});

export function useFieldContext(): FieldContextValue {
  return useContext(FieldContext);
}
