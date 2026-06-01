FROM node:20-alpine AS nextjs-ui
WORKDIR /app

# Copy package files first
COPY package*.json ./
RUN npm ci

# Copy application files
COPY . .

# Build production app
ENV NODE_ENV=production
RUN npm run build

EXPOSE 3000
CMD ["npm", "run", "start"]
