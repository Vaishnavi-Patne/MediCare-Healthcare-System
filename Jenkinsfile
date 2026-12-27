pipeline {
    agent any

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Docker Version Check') {
            steps {
                bat '"C:\\Users\\97335\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe" --version'
            }
        }

        stage('Build Docker Image') {
            steps {
                bat '"C:\\Users\\97335\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe" build -t medicare-healthcare-system-medicare:latest .'
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                bat 'kubectl set image deployment/medicare-deployment medicare=medicare-healthcare-system-medicare:latest'
                bat 'kubectl rollout status deployment/medicare-deployment'
            }
        }
    }

    post {
        success {
            echo 'MediCare CI/CD Pipeline completed successfully!'
        }

        failure {
            echo 'MediCare CI/CD Pipeline failed!'
        }
    }
}