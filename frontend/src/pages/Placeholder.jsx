export default function Placeholder({ title, note }) {
  return (
    <section>
      <h2>{title}</h2>
      <p className="muted">{note}</p>
    </section>
  )
}
