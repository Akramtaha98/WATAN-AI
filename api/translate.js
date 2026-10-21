// Translation is intentionally disabled under the Malay-only policy.
export default async function handler(request, response) {
  if (request.method !== "POST") return response.status(405).json({detail:"Kaedah tidak dibenarkan."});
  return response.status(403).json({detail:"WATAN AI hanya beroperasi dalam Bahasa Melayu dan tidak menyediakan perkhidmatan terjemahan."});
}
