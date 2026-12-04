function App() {
  const testElectron = async () => {
    // @ts-ignore
    const result = await window.electronAPI.ping();
    console.log(result); // должно вывести "pong from main process"
  };

  return (
    <div>
      <h1>AI Model Manager</h1>
      <button onClick={testElectron}>Проверить связь с Electron</button>
    </div>
  );
}

export default App;