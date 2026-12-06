

export async function getHealth() {

    try {
        const url = `${import.meta.env.VITE_API_URL}/api/health`;
            const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        console.error("Error fetching health status:", error);
        throw error;
    }
}