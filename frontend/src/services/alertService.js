import { INITIAL_ALERTS } from '../data/alerts';

export const alertService = {
  getAll() {
    return Promise.resolve([...INITIAL_ALERTS]);
  }
};
