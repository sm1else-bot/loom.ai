import { useEffect, useRef } from "react";
import { Network } from "vis-network";
import { DataSet } from "vis-data";
import type { GraphData } from "../pages/Chat";

interface Props {
  data: GraphData;
  onSelectNode: (node: GraphData["nodes"][0]) => void;
}

export default function GraphView({ data, onSelectNode }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const networkRef = useRef<Network | null>(null);

  useEffect(() => {
    if (!containerRef.current || data.nodes.length === 0) return;

    const nodes = new DataSet(
      data.nodes.map((n) => {
        const isConcept = n.type === "concept";
        const isResource = n.type === "resource";
        const isExample = n.type === "example";

        return {
          id: n.id,
          label: n.label.length > 28 ? n.label.slice(0, 26) + "…" : n.label,
          color: {
            background: isConcept ? "#00ff88" : isResource ? "#2d5a9e" : "#c97c1a",
            border: isConcept ? "#00cc6a" : isResource ? "#4a90e2" : "#f5a623",
            highlight: {
              background: isConcept ? "#ffffff" : isResource ? "#6aaeee" : "#f5c842",
              border: isConcept ? "#00ff88" : isResource ? "#4a90e2" : "#f5a623",
            },
            hover: {
              background: isConcept ? "#afffda" : isResource ? "#3d6fb5" : "#e8933a",
              border: isConcept ? "#00cc6a" : isResource ? "#4a90e2" : "#f5a623",
            },
          },
          font: {
            color: isConcept ? "#0a0a0f" : "#e8e8f0",
            size: isConcept ? 12 : 10,
            face: "Inter, system-ui, sans-serif",
            background: isConcept ? "none" : "none",
          },
          shape: isConcept ? "dot" : "box",
          size: isConcept ? 14 : undefined,
          borderWidth: isResource ? 1 : 0,
          margin: isResource ? { top: 4, bottom: 4, left: 6, right: 6 } : undefined,
        };
      })
    );

    const edges = new DataSet(
      data.edges.map((e, i) => ({
        id: i,
        from: e.from,
        to: e.to,
        arrows: e.type === "prereq_of" ? { to: { enabled: true, scaleFactor: 0.6 } } : undefined,
        color: {
          color:
            e.type === "prereq_of" ? "#00ff88"
            : e.type === "explains" ? "#4a90e2"
            : e.type === "exemplifies" ? "#f5a623"
            : "#555566",
          opacity: 0.7,
          highlight: "#ffffff",
        },
        dashes: e.type === "siblings" || e.type === "contrasts_with",
        width: e.type === "prereq_of" ? 1.5 : 1,
        smooth: { type: "curvedCW", roundness: 0.1, enabled: true },
      }))
    );

    const options = {
      physics: {
        enabled: true,
        barnesHut: {
          gravitationalConstant: -12000,
          centralGravity: 0.2,
          springLength: 160,
          springConstant: 0.03,
          damping: 0.15,
          avoidOverlap: 0.8,
        },
        stabilization: { iterations: 300 },
      },
      interaction: {
        hover: true,
        tooltipDelay: 100,
        navigationButtons: false,
        keyboard: false,
        zoomView: true,
      },
      layout: { improvedLayout: true },
    };

    if (networkRef.current) {
      networkRef.current.destroy();
    }

    const network = new Network(containerRef.current, { nodes, edges }, options);
    networkRef.current = network;

    network.on("click", (params) => {
      if (params.nodes.length > 0) {
        const nodeId = params.nodes[0] as string;
        const node = data.nodes.find((n) => n.id === nodeId);
        if (node) onSelectNode(node);
      }
    });

    return () => {
      network.destroy();
      networkRef.current = null;
    };
  }, [data, onSelectNode]);

  if (data.nodes.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center h-full gap-3 text-zinc-600">
        <div className="flex items-center gap-4 text-xs">
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-emerald-400 inline-block" />
            concept
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-2 rounded-sm bg-blue-600 inline-block" />
            source
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-2 rounded-sm bg-amber-500 inline-block" />
            example
          </span>
        </div>
        <p className="text-sm">Ask a question to explore the graph</p>
      </div>
    );
  }

  return (
    <div className="relative w-full h-full">
      <div ref={containerRef} className="w-full h-full" style={{ background: "#0a0a0f" }} />
      {/* Legend */}
      <div className="absolute bottom-3 left-3 flex items-center gap-3 text-xs text-zinc-500 bg-zinc-950/80 px-3 py-1.5 rounded-lg border border-zinc-800">
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 inline-block" />
          concept
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-1.5 rounded-sm bg-blue-600 inline-block" />
          source
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-1.5 rounded-sm bg-amber-500 inline-block" />
          example
        </span>
      </div>
    </div>
  );
}
