# AR Dream Home

A modern web application for AI-powered kitchen design generation using FastAPI and OpenAI's GPT Image models.

## Features

- 🎨 **AI-Powered Design Generation**: Generate realistic kitchen designs using OpenAI's GPT Image models
- 🔐 **User Authentication**: Secure user registration and login system
- 💳 **Subscription Plans**: Multiple subscription tiers (Free, Starter, Premium)
- 📸 **Image Upload**: Upload reference images for personalized design generation
- 📊 **Design History**: Save and manage your generated designs (Starter & Premium plans)
- 💰 **Payment Integration**: Secure payment processing for subscriptions
- 🎯 **Interactive Assistant**: Step-by-step assistant to capture design preferences
- 📱 **Responsive Design**: Beautiful, modern UI that works on all devices

## Tech Stack

- **Backend**: FastAPI (Python 3.12+)
- **Database**: SQLite with SQLAlchemy ORM
- **AI/ML**: OpenAI GPT Image models (gpt-image-1.5)
- **Authentication**: JWT tokens
- **Frontend**: HTML5, CSS3 (Tailwind CSS), JavaScript
- **Image Processing**: Pillow (PIL)
- **Server**: Uvicorn/Gunicorn

## Prerequisites

- Python 3.12 or higher
- pip (Python package manager)
- OpenAI API key (for AI image generation)

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd ar-dream-home
   ```

2. **Create a virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   
   Create a `.env` file in the root directory:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here
   OPENAI_PROJECT_ID=your_project_id_if_using_project_key  # Optional
   SECRET_KEY=your_secret_key_for_jwt_tokens
   DATABASE_URL=sqlite:///./ar-db.db
   ```

5. **Initialize the database**
   
   The database will be created automatically on first run. If you need to run migrations:
   ```bash
   # Run any migration scripts if needed
   python migrations/add_subscription_columns.py
   python migrations/add_design_history.py
   python migrations/upgrade_user_to_premium.py
   ```

6. **Create necessary directories**
   ```bash
   mkdir -p static/uploads static/generated
   ```

## Running the Application

### Development Mode

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The application will be available at `http://localhost:8000`

### Production Mode

```bash
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## Project Structure

```
ar-dream-home/
├── main.py                 # FastAPI application entry point
├── requirements.txt         # Python dependencies
├── routers/                # API route handlers
│   ├── assistant.py       # AI design generation endpoints
│   ├── user.py            # User management endpoints
│   ├── account.py         # Account management endpoints
│   └── payment.py         # Payment processing endpoints
├── models/                 # SQLAlchemy database models
│   └── model.py           # User, Payment, DesignHistory models
├── schemas/                # Pydantic schemas for validation
├── database/               # Database configuration
├── services/               # Business logic services
│   └── subscription_service.py
├── auth/                   # Authentication utilities
├── migrations/             # Database migration scripts
├── static/                 # Static files (CSS, JS, images)
│   ├── uploads/           # User uploaded images
│   └── generated/        # AI generated images
├── templates/              # Jinja2 HTML templates
└── tokens.py               # JWT token utilities
```

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register a new user
- `POST /api/auth/login` - User login
- `POST /api/auth/logout` - User logout

### Assistant
- `POST /api/assistant/generate` - Generate AI kitchen design
- `GET /api/assistant/history` - Get design history (authenticated)
- `DELETE /api/assistant/history/{id}` - Delete design from history

### User Management
- `GET /api/user/me` - Get current user profile
- `PUT /api/user/me` - Update user profile

### Account
- `GET /api/account/subscription` - Get subscription details
- `POST /api/account/upgrade` - Upgrade subscription plan

### Payment
- `POST /api/payment/create-checkout` - Create payment checkout session
- `POST /api/payment/webhook` - Stripe webhook handler

## Subscription Plans

### Free Plan
- 1 AI design generation (IP-based)
- No design history
- Basic features

### Starter Plan
- 10 AI design generations per month
- Design history (save generated designs)
- Email support

### Premium Plan
- Unlimited AI design generations
- Full design history
- Priority support
- Advanced features

## Configuration

### OpenAI API Setup

1. Get your API key from [OpenAI Platform](https://platform.openai.com/)
2. Add it to your `.env` file as `OPENAI_API_KEY`
3. If using a project-based API key, also set `OPENAI_PROJECT_ID`

### Database

The application uses SQLite by default. For production, consider using PostgreSQL:

1. Update `DATABASE_URL` in `.env`
2. Update database connection in `database/database.py`

## Development

### Running Tests

```bash
# Add test commands here when tests are implemented
pytest
```

### Code Style

The project follows PEP 8 Python style guidelines. Consider using:
- `black` for code formatting
- `flake8` for linting
- `mypy` for type checking

## Deployment

### Using Gunicorn

```bash
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
```

### Using Docker (Optional)

Create a `Dockerfile` and `docker-compose.yml` for containerized deployment.

## Security Considerations

- Never commit `.env` files or API keys
- Use strong secret keys for JWT tokens
- Enable HTTPS in production
- Regularly update dependencies
- Implement rate limiting for API endpoints
- Validate and sanitize all user inputs

## Troubleshooting

### Common Issues

1. **OpenAI API Errors**
   - Verify your API key is correct
   - Check your OpenAI account has sufficient credits
   - Ensure the API key has access to GPT Image models

2. **Database Errors**
   - Ensure database file has write permissions
   - Run migration scripts if schema changes

3. **Image Upload Issues**
   - Check `static/uploads` directory exists and is writable
   - Verify file size limits in FastAPI configuration

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

[Specify your license here]

## Support

For support, email [your-email@example.com] or open an issue in the repository.

## Acknowledgments

- OpenAI for GPT Image models
- FastAPI team for the excellent framework
- All contributors and users

---

**Note**: This is a production application. Ensure all security best practices are followed before deploying to a public server.
