// Authors' review preview: the draft gizmo page outside the site shell, built as a standalone bundle for a private
// claude.ai artifact. Same content and components as the warehouse draft.
import { createRoot } from "react-dom/client";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeRaw from "rehype-raw";
import "@/index.css";
import content from "@/content/immigrant-hr1-coverage";
import { ihcEmbeds } from "@/components/ihc/ihcEmbeds";

(window as any).__IHC_DATA_BASE__ = "./data";


const unwrap = ({ node, children, ...rest }: any) => {
  const only = node?.children?.length === 1 && node.children[0].type === "element" && String(node.children[0].tagName).startsWith("ihc-");
  return only ? <>{children}</> : <p {...rest}>{children}</p>;
};

createRoot(document.getElementById("root")!).render(
  <div className="min-h-screen bg-white text-charcoal">
    <main className="mx-auto max-w-4xl px-4 py-10" style={{ paddingLeft: "max(16px, env(safe-area-inset-left, 0px))", paddingRight: "max(16px, env(safe-area-inset-right, 0px))" }}>
      <div className="font-sans text-[13px] text-steel"><span className="font-serif font-bold text-cobalt">Gizmo Warehouse</span> by Joe Eichenbaum | 17A · draft for review</div>
      <h1 className="mt-2 font-serif font-bold leading-tight text-cobalt" style={{ fontSize: "clamp(32px, 5vw, 44px)" }}>Covering refugees and asylees after H.R. 1</h1>
      <article className="prose prose-slate mt-6 max-w-none prose-headings:font-serif prose-headings:text-cobalt">
        <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeRaw]} components={{ ...ihcEmbeds, p: unwrap } as any}>
          {content}
        </ReactMarkdown>
      </article>
    </main>
  </div>,
);
