const tokens = new Map();

export const store = {
  async refresh(token) {
    return tokens.get(token) ?? null;
  },
};
