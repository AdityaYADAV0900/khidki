import { INITIAL_WORKERS } from '../data/workers';

export const workerService = {
  getAll() {
    return Promise.resolve([...INITIAL_WORKERS]);
  }
};
