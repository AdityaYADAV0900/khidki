import { INITIAL_HOUSEHOLDS } from '../data/households';

export const householdService = {
  getAll() {
    return Promise.resolve([...INITIAL_HOUSEHOLDS]);
  }
};
