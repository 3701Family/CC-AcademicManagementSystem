const DEFAULT_MAX_DEPTH = 10;

export class PageStack {
  constructor({ maxDepth = DEFAULT_MAX_DEPTH } = {}) {
    this.maxDepth = maxDepth;
    this.items = [];
  }

  get depth() {
    return this.items.length;
  }

  get top() {
    return this.items[this.items.length - 1] ?? null;
  }

  get canPop() {
    return this.items.length > 1;
  }

  createNode(match, extra = {}) {
    return {
      name: match.name ?? match.route?.name,
      route: match.route ?? null,
      title: match.route?.title ?? match.name ?? "",
      params: { ...(match.params ?? {}) },
      query: { ...(match.query ?? {}) },
      scrollTop: 0,
      state: {},
      ...extra,
    };
  }

  reset(node) {
    this.items = [node];
    return node;
  }

  replace(node) {
    if (!this.items.length) return this.reset(node);
    this.items[this.items.length - 1] = node;
    return node;
  }

  push(node) {
    const top = this.top;
    if (top && top.name === node.name && JSON.stringify(top.params) === JSON.stringify(node.params)) {
      this.items[this.items.length - 1] = node;
      return node;
    }
    this.items.push(node);
    if (this.items.length > this.maxDepth) {
      // Keep the root and the two most recent levels, dropping the oldest
      // intermediate detail pages to prevent unbounded growth.
      this.items.splice(1, this.items.length - this.maxDepth);
    }
    return node;
  }

  pop() {
    if (this.items.length <= 1) return this.top;
    this.items.pop();
    return this.top;
  }

  hydrate(match, { defaultRoot = null, parent = null } = {}) {
    const nodes = [];
    if (defaultRoot && defaultRoot.name !== match.name) {
      nodes.push(this.createNode(defaultRoot, { virtual: true }));
    }
    if (parent && parent.name !== match.name && parent.name !== defaultRoot?.name) {
      nodes.push(this.createNode(parent, { virtual: true }));
    } else if (parent && parent.name === defaultRoot?.name && nodes.length === 1) {
      nodes.push(this.createNode(parent, { virtual: true }));
    }
    nodes.push(this.createNode(match));
    this.items = nodes.slice(-this.maxDepth);
    return this.top;
  }

  findBy(name, params = {}) {
    const paramsKey = JSON.stringify(params ?? {});
    for (let index = this.items.length - 1; index >= 0; index -= 1) {
      const item = this.items[index];
      if (item.name === name && JSON.stringify(item.params ?? {}) === paramsKey) return item;
    }
    return null;
  }

  clear() {
    this.items = [];
  }
}
