# Document Change Intelligence - Frontend

A beautiful and user-friendly interface for analyzing documentation changes and generating update suggestions.

## Features

### 🔍 Change Summary Page
- Enter a change summary describing your code/API changes
- Search for similar documentation chunks using vector similarity
- View similarity scores for each document chunk
- Select relevant chunks for update generation
- Auto-selects chunks with high similarity (>70%)

### 📝 Review Changes Page
- View suggested documentation updates in a beautiful diff view
- Promptless-inspired UI with file-by-file review
- Side-by-side comparison of original vs suggested changes
- Actions: Approve, Edit, or Reject changes per file
- Statistics and analytics tabs

## Getting Started

### Prerequisites
- Node.js (v16 or higher)
- Backend server running on `http://localhost:8000`

### Installation

```bash
cd frontend
npm install
```

### Running the Application

```bash
npm run dev
```

The application will start on `http://localhost:5173`

### API Configuration

The frontend expects the backend API to be running on `http://localhost:8000`. If your backend is on a different port, update the `API_BASE_URL` in:
- `src/pages/ChangeSummaryPage.tsx`

## Usage Flow

1. **Enter Change Summary**: Describe your changes in natural language
   - Example: "Updated OTP validation API to require email verification"

2. **Search Documents**: Click "Search Similar Documents"
   - The system uses vector similarity to find relevant documentation

3. **Select Chunks**: Review results and select chunks to update
   - High-similarity chunks (>70%) are auto-selected
   - Toggle selection by clicking on cards

4. **Generate Updates**: Click "Generate Update Suggestions"
   - The AI analyzes selected chunks and generates suggestions

5. **Review Changes**: View suggested changes in the review page
   - Expand files to see chunk-by-chunk diffs
   - Approve, edit, or reject changes

## Architecture

- **React 19** with TypeScript
- **React Router** for navigation
- **Vite** for fast development and building
- **CSS Modules** for styling

## API Endpoints Used

- `POST /docs/search` - Search for similar documents
- `POST /docs/suggest-updates` - Generate update suggestions

## Building for Production

```bash
npm run build
```

The built files will be in the `dist` directory.

## Development

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run preview` - Preview production build
- `npm run lint` - Run ESLint

## Notes

- The application requires the backend to be running
- Make sure CORS is properly configured on the backend
- The UI is responsive and works on mobile devices
