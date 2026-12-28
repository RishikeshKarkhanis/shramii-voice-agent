# Shramii Customer Workflow

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	calling(calling)
	detail(detail)
	rag(rag)
	decision(decision)
	handoff(handoff)
	__end__([<p>__end__</p>]):::last
	__start__ --> calling;
	calling -. &nbsp;end&nbsp; .-> __end__;
	calling -.-> decision;
	calling -.-> detail;
	calling -.-> handoff;
	detail -.-> decision;
	detail -.-> handoff;
	detail -.-> rag;
	handoff --> decision;
	rag -.-> detail;
	rag -.-> handoff;
	decision --> __end__;
	detail -.-> detail;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```
