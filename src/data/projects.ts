
export interface Project {
  id: string;
  title: string;
  category: string;
  description: string;
  image: string;
  thumbnail: string;
  technologies: string[];
  projectUrl?: string;
  featured?: boolean;
}

export const projects: Project[] = [];

/*
  Add your real projects here after your images are ready.

  Example structure (not an actual project):

  {
    id: "unique-project-id",
    title: "Your Project Name",
    category: "Web Development",
    description: "Your actual project description.",
    image: "/images/portfolio/featured/project-name.jpg",
    thumbnail: "/images/portfolio/cards/project-name.jpg",
    technologies: ["Astro", "JavaScript"],
    projectUrl: "https://example.com",
    featured: true
  }
*/
