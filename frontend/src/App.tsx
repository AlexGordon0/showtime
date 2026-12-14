import { useCinemas } from "./api/queries";

function App() {
  const cinemas = useCinemas();

  if (cinemas.isPending) return <p>Loading...</p>;
  if (cinemas.isError) return <p>Error: {String(cinemas.error)}</p>;

  return (
    <>
      <h1>Showtime</h1>
      <p>{cinemas.data.length} cinemas</p>
      <ul>
        {cinemas.data.slice(0, 5).map((c) => (
          <li key={c.id}>
            {c.name} ({c.chain.name})
          </li>
        ))}
      </ul>
    </>
  );
}

export default App;
