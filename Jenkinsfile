pipeline {
    agent any

    stages {

        stage('Checkout') {
            steps {
                checkout scm
                echo 'GitHub source code checked out successfully'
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

    }

    post {
        success {
            echo 'MediCare CI Pipeline completed successfully!'
        }

        failure {
            echo 'MediCare CI Pipeline failed!'
        }
    }
}